from datetime import datetime,timedelta,date
from pathlib import Path
import json,re,requests,xlsxwriter as xl,openpyxl
from bs4 import BeautifulSoup
url='https://service.most.gov.cn/kjjh_tztg_all/20261203/5954.html'
gurl='https://www.shyp.gov.cn/shypq/xwzx-gwyxx/20261123/517288.html'
src=json.load(open('build/rows.json',encoding='utf8'))
soup=BeautifulSoup(requests.get(url,timeout=12).content.decode('utf8'),'html.parser')
public=''.join(soup.stripped_strings)
assert '四大慢病重大专项' in public
days=[date(2026,12,1)+timedelta(days=i) for i in range(90)]
off={date(2027,1,1)}|{date(2027,2,i) for i in range(5,14)}
extra={date(2027,1,31),date(2027,2,14)}
work=[d for d in days if d in extra or d.weekday()<5 and d not in off]
records=[]
for key,row in src.items():
 i=int(key)
 pages=[public] if i==27 else row['pages']
 text=''.join(pages)
 matches=list(re.finditer(r'(?:(20\d\d)年)?(\d+)月(\d+)日(\d{1,2})[:：](\d\d)',text))
 assert len(matches)==3,(i,len(matches))
 stamps=[];numbers=[]
 for m in matches:
  y,mo,d,h,mi=m.groups()
  stamps.append(datetime(int(y or stamps[0].year),int(mo),int(d),int(h),int(mi)))
  numbers.append(1+sum(len(''.join(pages[:j]))<=m.start() for j in range(1,len(pages))))
 a,b,c=stamps
 assert a<b<c and '受理时间' in text[matches[0].start()-20:matches[0].start()]
 cutoff=datetime.combine([d for d in work if d<c.date()][-10],c.time())
 records.append((i,row['title'],a,b,c,cutoff,row,numbers))
records.sort(key=lambda x:(x[4],x[0]))
out=Path('项目申报与组织推荐时间表.xlsx')
book=xl.Workbook(out)
def fmt(**kw):
 return book.add_format(dict(font_name='微软雅黑',font_size=10,valign='vcenter',font_color='#16324A')|kw)
title=fmt(bg_color='#153954',font_color='white',bold=True,font_size=15,indent=1)
note=fmt(bg_color='#E7F2F7',font_color='#24546C',indent=1)
header=fmt(bg_color='#235674',font_color='white',bold=True,align='center',text_wrap=True)
highlight=fmt(bg_color='#08766B',font_color='white',bold=True,align='center',text_wrap=True)
def sheet(name,head,desc,labels,widths,n,freeze):
 w=book.add_worksheet(name);w.hide_gridlines(2);w.set_zoom(85);w.freeze_panes(3,freeze)
 w.set_landscape();w.set_paper(9);w.fit_to_pages(1,0);w.repeat_rows(0,2)
 w.set_margins(.25,.25,.4,.45);w.set_footer('&L申报指南   |   '+name+'&R&P / &N')
 w.merge_range(0,0,0,len(labels)-1,head,title)
 w.merge_range(1,0,1,len(labels)-1,desc,note)
 for j,h in enumerate(labels):
  w.set_column(j,j,widths[j]);w.write(2,j,h,highlight if '提前' in h else header)
 w.set_row(0,34);w.set_row(1,26);w.set_row(2,34);w.autofilter(2,0,n+2,len(labels)-1)
 return w
main=sheet('申报时间表','项目申报与组织推荐时间表    /    34 项','按组织推荐截止时间由早到晚排列。提前 10 个工作日为内部测算，保留原时刻，不含推荐截止当天。橙色标出截至 2026-12-22 已过的内部日期。',['名单序号','申报指南名称','网上填报开始','网上填报截止','组织推荐截止','提前 10 个工作日\n内部截止时间','时间依据'],[11,60,22,22,22,23,19],len(records),2)
sources=sheet('通知核对','通知核对    /    按平台名单顺序','序号沿用平台名单。第 13 项标题不含“申报指南”。第 27 项压缩包无通知，依据国家科技管理信息系统公开通知。页码为 PDF 文件页码。',['名单序号','申报指南名称','发布日期','附件数','通知文件或来源','填报页','推荐页'],[11,54,16,10,63,11,11],len(records),2)
cal=sheet('工作日历','工作日历    /    2026-12-01 至 2027-02-28','周末休息，调休上班日计入工作日。右侧为计算使用的工作日序列，请保持升序。',['日期','星期','是否工作日','调整说明','工作日序列','日历依据'],[18,11,16,25,21,38],len(days),0)
cal.autofilter(2,0,92,3)
base=[]
for bg in ['#FFFFFF','#F1F6FA']:
 def alt(**kw):return fmt(**(dict(bg_color=bg,bottom=1,bottom_color='#DDE6EB')|kw))
 base.append([alt(align='center'),alt(text_wrap=True,indent=1),alt(align='center',num_format='yyyy-mm-dd hh:mm'),alt(align='center',num_format='yyyy-mm-dd'),alt(font_color='#0B6195',underline=1,text_wrap=True,align='center'),alt(align='center',num_format='yyyy-mm-dd hh:mm',bold=True,bg_color='#DBF3EB',font_color='#075D50')])
late=fmt(align='center',num_format='yyyy-mm-dd hh:mm',bold=True,bg_color='#FCE4CE',font_color='#9C410D')
for j,d in enumerate(days,3):
 f=base[j%2];cal.set_row(j,21);cal.write(j,0,d,f[3]);cal.write(j,1,'星期'+'一二三四五六日'[d.weekday()],f[0]);cal.write(j,2,'是' if d in work else '否',f[0])
 cal.write(j,3,'春节调休上班' if d in extra else '元旦假期' if d in [date(2027,1,z) for z in (1,2,3)] else '春节假期' if d in off else '',f[0])
 if j-3<len(work):cal.write(j,4,work[j-3],f[3])
cal.write_url(3,5,gurl,base[0][4],'国务院办公厅 2027 年放假安排')
for j,(i,t,a,b,c,cut,row,nums) in enumerate(records,3):
 f=base[j%2];main.set_row(j,50)
 main.write(j,0,i,f[0]);main.write(j,1,t,f[1])
 for k,v in enumerate([a,b,c],2):main.write_datetime(j,k,v,f[2])
 rg=f"'工作日历'!$E$4:$E${3+len(work)}"
 formula=f'=INDEX({rg},MATCH(INT(E{j+1})-1,{rg},1)-9)+MOD(E{j+1},1)'
 main.write_formula(j,5,formula,late if cut.date()<date(2026,12,22) else f[5],(cut-datetime(1899,12,30)).total_seconds()/86400)
 main.write_url(j,6,url if i==27 else 'external:'+row['pdf'],f[4],'公开通知' if i==27 else f'通知第 {nums[0]}、{nums[-1]} 页' if nums[0]!=nums[-1] else f'通知第 {nums[0]} 页')
for j,(i,t,a,b,c,cut,row,nums) in enumerate(sorted(records),3):
 f=base[j%2];sources.set_row(j,62)
 for k,v in enumerate([i,t,date.fromisoformat(row['day']),row['num']]):sources.write(j,k,v,f[[0,1,3,0][k]])
 sources.write_url(j,4,url if i==27 else 'external:'+row['pdf'],f[4],'国家卫生健康委科教司公开通知（包内无通知）' if i==27 else Path(row['pdf']).name)
 for k,v in enumerate([nums[0],nums[2]],5):sources.write(j,k,'网页' if i==27 else v,f[0])
book.close()
wb=openpyxl.load_workbook(out,data_only=True)
for j,rec in enumerate(records,4):
 x=wb.worksheets[0];assert [x.cell(j,k).value for k in range(1,7)]==list(rec[:6])
 d=rec[4];n=0
 while n<10:
  d-=timedelta(days=1)
  if d.date() in extra or (d.weekday()<5 and d.date() not in off):n+=1
 assert d==rec[5]
print(len(records),len(work),[(r[0],str(r[5])) for r in records[:6]],records[-1][5])
print(openpyxl.load_workbook(out).worksheets[0]['F4'].value)
