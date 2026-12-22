import sqlite3,zipfile,re,fitz,shutil,json
from pathlib import Path
Path('build').mkdir(exist_ok=True)
db=sqlite3.connect('记录.sqlite')
rows={}
for i,t,d,f in db.execute('select position+1,title,published,folder from listing join guides using(title,published) where saved is not null order by position'):
 p=Path('已下载')/f
 dest=p/'附件'
 dest.mkdir(exist_ok=True)
 z=zipfile.ZipFile(next(p.glob('*.zip')))
 assert z.testzip() is None
 for n in z.namelist():
  assert Path(n).name==n
  target=dest/n
  if not target.exists():z.extract(n,dest)
  assert target.read_bytes()==z.read(n)
 ns=[n for n in z.namelist() if '通知' in n]
 if not ns:print('missing',i,z.namelist())
 pdf=dest/ns[0] if ns else next(p.glob('*.pdf'))
 doc=fitz.open(pdf)
 pages=[re.sub(r'\s','',x.get_text()) for x in doc]
 s=''.join(pages)
 print(i,t[:10],len(pages),len(s),','.join(re.findall(r'\d{1,2}月\d{1,2}日.{0,5}',s)[-6:]))
 rows[i]=dict(title=t,day=d,pdf=str(pdf),pages=pages,num=len(z.namelist()))
Path('build/rows.json').write_text(json.dumps(rows,ensure_ascii=False),'utf8')
