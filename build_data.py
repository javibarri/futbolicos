# Genera standings.json (clasificaciones de ESPN) y data.json con partidos.txt (horas y canales) + ESPN (resultados, goles, partidos que falten).
# Uso: python3 build_data.py
# Línea de partidos.txt: fecha|liga|hora|local|visitante|canales separados por coma|extras (top, tbc, aplazado)
# Los partidos nuevos de ESPN (próximos 16 días) se añaden solos a partidos.txt con el canal habitual de la liga.
# Imprime CAMBIO HORA cuando ESPN y partidos.txt no coinciden: hay que revisarlo a mano.
import json,os,subprocess,datetime as D
from zoneinfo import ZoneInfo
os.chdir(os.path.dirname(os.path.abspath(__file__)))
M=ZoneInfo('Europe/Madrid');now=D.datetime.now(M)
L={'laliga':'esp.1','segunda':'esp.2','copa':'esp.copa_del_rey','supercopa':'esp.super_cup','champions':'uefa.champions','premier':'eng.1','seriea':'ita.1','bundesliga':'ger.1','ligue1':'fra.1'}
# Canal con el que las guías dan todos los partidos de la liga
TV={'segunda':'LaLiga TV Hypermotion','premier':'DAZN','seriea':'DAZN','bundesliga':'DAZN','ligue1':'DAZN'}
N=dict(x.split('=') for x in '''1. FC Union Berlin=Union Berlín;AC Milan=Milan;AEK Athens=AEK Atenas;AFC Bournemouth=Bournemouth;AJ Auxerre=Auxerre;AS Monaco=Mónaco;AS Roma=Roma;Antequera CF=Antequera;Atlético Madrid=Atlético de Madrid;Bayern Munich=Bayern;Bodo/Glimt=Bodø/Glimt;Bologna=Bolonia;Borussia Mönchengladbach=Gladbach;Brighton & Hove Albion=Brighton;CD Sabadell=Sabadell;CE Europa=Europa;Celta Vigo=Celta;Club Brugge=Brujas;Coventry City=Coventry;Eintracht Frankfurt=Eintracht;FC Andorra=Andorra;FC Augsburg=Augsburgo;FC Cologne=Colonia;FC Porto=Oporto;Fenerbahce=Fenerbahçe;Feyenoord Rotterdam=Feyenoord;Hamburg SV=Hamburgo;Internazionale=Inter;Ipswich Town=Ipswich;LASK Linz=LASK;Le Havre AC=Le Havre;Leeds United=Leeds;Lyon=Lyon;Marseille=Marsella;Napoli=Nápoles;Newcastle United=Newcastle;Nice=Niza;PSV Eindhoven=PSV;Paris FC=París FC;Paris Saint-Germain=PSG;RC Celta Fortuna=Celta B;Racing Santander=Racing;Real Betis=Betis;Real Oviedo=Oviedo;Real Sociedad II=Real Sociedad B;Real Valladolid=Valladolid;SC Freiburg=Friburgo;SC Paderborn 07=Paderborn;SV Elversberg=Elversberg;Sabah FK=Sabah;Shakhtar Donetsk=Shakhtar;Slavia Prague=Slavia Praga;Sporting Gijón=Sporting;Stade Rennais=Rennes;Strasbourg=Estrasburgo;TSG Hoffenheim=Hoffenheim;Tottenham Hotspur=Tottenham;VfB Stuttgart=Stuttgart;Viking FK=Viking'''.split(';'))
lo,hi=now-D.timedelta(days=3),now+D.timedelta(days=16)
E={}
for lg,s in L.items():
    for mo in sorted({x.strftime('%Y%m') for x in(lo,now,hi)}):
        r=subprocess.run(['curl','-sf','--compressed','--retry','2','-m','30',f'https://site.api.espn.com/apis/site/v2/sports/soccer/{s}/scoreboard?dates={mo}&limit=300'],capture_output=True)
        if r.returncode:print('ESPN FALLA',lg,mo);continue
        for e in json.loads(r.stdout).get('events',[]):
            c=e['competitions'][0];t={x['homeAway']:x for x in c['competitors']}
            k=D.datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(M)
            E[lg,*(N.get(t[h]['team']['displayName'],t[h]['team']['displayName']) for h in('home','away')),k.strftime('%Y%m')]=(k,e,c,t)
rows=[];lines=open('partidos.txt',encoding='utf8').read().splitlines()
def add(l):
    p=[x.strip() for x in l.split('|')]+['']
    d,lg,h,a,b,tv,ex=p[:7];assert lg in L,l
    rows.append((D.datetime.fromisoformat(f'{d}T{h}').replace(tzinfo=M),lg,a,b,[t.strip() for t in tv.split(',') if t.strip()],ex.split()))
for l in lines:
    if l.strip() and l[0]!='#':add(l)
have={(r[1],r[2],r[3],r[0].strftime('%Y%m')) for r in rows};new=[]
for q,(k,e,c,t) in E.items():
    if lo<=k<=hi and q not in have:
        new.append(f"{k:%Y-%m-%d}|{q[0]}|{k:%H:%M}|{q[1]}|{q[2]}|{TV.get(q[0],'')}|{'' if c.get('timeValid',True) else 'tbc'}");add(new[-1])
if new:
    open('partidos.txt','a',encoding='utf8').write('\n'.join(new)+'\n');print('AÑADIDOS:',*new,sep='\n  ')
out=[]
for k,lg,a,b,tv,ex in rows:
    if k<now-D.timedelta(days=7):continue
    m=dict(l=lg,k=k.isoformat(),a=a,b=b,tv=tv)
    for x in ex:assert x in('top','tbc','aplazado'),(a,b,x);m[x]=1
    x=E.get((lg,a,b,k.strftime('%Y%m')))
    if x:
        ek,e,c,t=x;m['id']=e['id'];m['ia'],m['ib']=t['home']['team']['id'],t['away']['team']['id'];st=e['status']['type']
        if c.get('timeValid',True) and ek!=k:print('CAMBIO HORA',lg,a,b,'nuestra',k.strftime('%d/%m %H:%M'),'ESPN',ek.strftime('%d/%m %H:%M'))
        if st['name'] in('STATUS_POSTPONED','STATUS_CANCELED'):m['aplazado']=1
        elif st['state']=='post':
            m['res']=[int(t['home']['score']),int(t['away']['score'])]
            if 'AET' in st['name']:m['fin']='Final, prórroga'
            if 'PEN' in st['name']:m['fin']='Final, penaltis %s-%s'%tuple(t[h].get('shootoutScore','?') for h in('home','away'))
            m['g']=[[g['clock']['displayValue'],(g.get('athletesInvolved') or [{}])[0].get('shortName',''),0 if str(g.get('team',{}).get('id'))==str(t['home']['team']['id']) else 1,'p.p.' if g.get('ownGoal') else 'pen.' if g.get('penaltyKick') else ''] for g in c.get('details',[]) if g.get('scoringPlay') and not g.get('shootout')]
    elif lo<=k<=hi:print('SIN FICHA ESPN',lg,a,b,k)
    out.append(m)
out.sort(key=lambda m:m['k'])
ids={m[s]:m['i'+s] for m in out if 'ia' in m for s in'ab'}
for m in out:
    for s in'ab':
        if 'i'+s not in m and m[s] in ids:m['i'+s]=ids[m[s]]
open('data.json','w',encoding='utf8').write('{"updated":"%s","matches":[\n'%now.isoformat(timespec='minutes')+',\n'.join(json.dumps(m,ensure_ascii=False,separators=(',',':')) for m in out)+'\n]}\n')
S={}
for lg,s in L.items():
    if lg in('copa','supercopa'):continue
    r=subprocess.run(['curl','-sf','--compressed','--retry','2','-m','30',f'https://site.api.espn.com/apis/v2/sports/soccer/{s}/standings'],capture_output=True)
    try:en=json.loads(r.stdout)['children'][0]['standings']['entries']
    except Exception:print('CLASIFICACIÓN FALLA',lg);continue
    S[lg]=[]
    for x in en:
        v={y['name']:int(y.get('value') or 0) for y in x['stats']};n=x['team']['displayName']
        S[lg].append([x['team']['id'],N.get(n,n),x.get('note',{}).get('description','')]+[v[q] for q in('points','gamesPlayed','wins','ties','losses','pointsFor','pointsAgainst')])
if len(S)==7:open('standings.json','w',encoding='utf8').write(json.dumps({'updated':now.isoformat(timespec='minutes'),'t':S},ensure_ascii=False,separators=(',',':')).replace('"],','"],\n').replace('],[','],\n['))
h=open('index.html',encoding='utf8').read();i=h.index('const K={};`');K=h[i+12:h.index('`.split(/[,',i)].replace('\n',',').split(',')
falta={t for m in out for t in(m['a'],m['b'])}-{' '.join(x.split(' ')[:-3]) for x in K}
if falta:print('SIN CAMISETA',falta)
print(len(out),'partidos,',sum('res' in m for m in out),'con resultado')
