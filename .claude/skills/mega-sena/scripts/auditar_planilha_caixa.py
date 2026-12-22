"""Auditoria da base contra a planilha oficial da Caixa. Lê o XML bruto e NÃO usa o código do projeto. Só lê; não grava nada.
Uso, na pasta do projeto: python3 -I .claude/skills/mega-sena/scripts/auditar_planilha_caixa.py Mega-Sena.xlsx"""
import zipfile,re,csv,sys,datetime as dt,collections,json
import xml.etree.ElementTree as ET
z=zipfile.ZipFile(sys.argv[1]);N="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ss=["".join(t.text or "" for t in si.iter(N+"t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
L=[];tam=collections.Counter()
for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(N+"row"):
    d={}
    cs=list(r.iter(N+"c"));tam[len(cs)]+=1
    for i,c in enumerate(cs):
        col=re.match("[A-Z]+",c.get("r"))[0] if c.get("r") else chr(65+i);v=c.find(N+"v");t=c.get("t")
        d[col]=ss[int(v.text)] if t=="s" else "".join(x.text or "" for x in c.iter(N+"t")) if t=="inlineStr" else (v.text if v is not None else None)
    L.append(d)
print("celulas por linha",dict(tam),"cabecalho",[L[0][k] for k in "ABCDEFGHIKLMNO"]);print("linhas de dados",len(L)-1)
inval=[];X={};dup=[]
for d in L[1:]:
    try:
        c=int(d["A"]);dia=dt.datetime.strptime(d["B"],"%d/%m/%Y").date();n=[int(d[k]) for k in "CDEFGH"]
        assert len(set(n))==6 and 1<=min(n) and max(n)<=60 and dia<=dt.date.today()
    except Exception as e: inval.append((d.get("A"),repr(e)));continue
    if c in X: dup.append(c)
    X[c]=(dia.isoformat(),tuple(sorted(n)),d)
seq=sorted(X);print("invalidos",inval,"duplicados",dup,"ausentes na planilha",sorted(set(range(1,seq[-1]+1))-set(seq)),"faixa",seq[0],seq[-1])
print("datas fora de ordem",[c for a,c in zip(seq,seq[1:]) if X[c][0]<X[a][0]])
B=[(int(r["concurso"]),r["data"],tuple(int(r[f"d{i}"]) for i in range(1,7))) for r in csv.DictReader(open("dados/megasena.csv"))]
print("base",len(B),"dup na base",[c for c,k in collections.Counter(b[0] for b in B).items() if k>1])
bs={c for c,_,_ in B}
print("na Caixa e nao na base",sorted(set(X)-bs),"na base e nao na Caixa",sorted(bs-set(X)))
print("divergencia de data",[(c,d,X[c][0]) for c,d,_ in B if c in X and X[c][0]!=d]);print("divergencia de dezenas",[(c,n,X[c][1]) for c,_,n in B if c in X and X[c][1]!=n])
print("conferidos campo a campo",sum(c in X and X[c][:2]==(d,n) for c,d,n in B),"campos",8*len(B))
m=lambda s: round(float(s.replace("R$","").replace(".","").replace(",",".")),2)
G=list(csv.DictReader(open("dados/ganhadores.csv")));dg=[]
for r in G:
    d=X[int(r["concurso"])][2];o=(int(d["I"]),m(d["K"]),int(d["L"]),m(d["M"]),int(d["N"]),m(d["O"]));l=tuple(float(r[k]) for k in("g6","r6","g5","r5","g4","r4"))
    if any(abs(a-b)>.005 for a,b in zip(o,l)): dg.append((int(r["concurso"]),"base",l,"caixa",o))
print("ganhadores comparados",len(G),"divergentes",len(dg));[print(x) for x in dg[:12]]
print("divergentes na quadra:",[x[0] for x in dg if x[2][4:]!=tuple(map(float,x[4][4:]))])
