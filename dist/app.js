"use strict";
const $=s=>document.querySelector(s);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeURL=v=>{try{const u=new URL(v);return u.protocol==="https:"?u.href:null}catch{return null}};
const anchor=(url,label,primary=false)=>safeURL(url)?'<a class="link '+(primary?"primary":"")+'" href="'+esc(safeURL(url))+'" target="_blank" rel="noopener noreferrer">'+esc(label)+'</a>':"";
const won=v=>Housing.natural(v)?v.toLocaleString("ko-KR")+"원":"확인 필요";
const price=v=>Housing.natural(v)?(v%10000===0?(v/10000).toLocaleString("ko-KR")+"만원":won(v)):"확인 필요";
const display=v=>v===null||v===undefined||v===""?"확인 필요":String(v);
const date=v=>{if(!v)return "성공 기록 없음";const d=new Date(v);return Number.isNaN(+d)?String(v):d.toLocaleString("ko-KR",{timeZone:"Asia/Seoul",hour12:false})+" KST"};
function read(key,fallback){try{return JSON.parse(localStorage.getItem("jipjari-"+key))??fallback}catch{return fallback}}
function save(key,value){try{localStorage.setItem("jipjari-"+key,JSON.stringify(value))}catch{}}
const defaultFilters={region:"서울",group:"청년",area:10,monthly:70,unknown:true};
let filters=read("filters",defaultFilters),profile=read("profile",{}),prefs={...Housing.defaults,...read("loan",{})};
if(!read("capitalDefaultRemoved",false)){delete filters.capital;save("filters",filters);save("capitalDefaultRemoved",true)}
let fav=new Set(read("favorites",[])),logs=read("alerts",[]),notices=[],sources=[],rows=[],found=[],tab="search",view="list",sort="verified",map=null,detail=null,limit=48,loading=true;
let month=new Date(Housing.day(new Date()).slice(0,7)+"-01T12:00:00Z");
const agencyKey=n=>String(n.agency)+"|"+String(n.id||n.url);
const nText=(n,u)=>[n.title,n.region,n.type,n.agency,u.address,u.complex,u.name,u.group,u.plan].filter(Boolean).join(" ");
function freshness(n){
  const src=sources.find(s=>s.agency===n.agency);
  if(n.detailStale)return "상세 재수집 대기 · 마지막 상세 확인 "+(n.detailCheckedAt?date(n.detailCheckedAt):"기록 없음");
  if(src && (src.error || /^(수집 실패|오프라인|불러오기 실패)/.test(src.status||"")))return "기관 수집 오류 · 보존한 공고입니다. 공식 원문에서 최신 정보를 확인하세요.";
  return "";
}
function correction(n){
  if(!n.supersededBy)return "";
  const current=notices.find(x=>x.agency===n.agency && String(x.id)===String(n.supersededBy));
  if(current)return '<p class="panel">정정 전 공고입니다. '+anchor(current.url,"공식 정정공고 열기",true)+'</p>';
  return '<p class="panel">정정 전 공고입니다. '+anchor(n.url,"공식 원문에서 최신 정정공고 확인")+'</p>';
}
function passes(row){
  if(row.n.supersededBy && !filters.previous)return false;
  const {n,u}=row,f=filters,fin=Housing.finance(u,prefs),s=nText(n,u),query=$("#q").value.trim().toLowerCase();
  if(query && !s.toLowerCase().includes(query))return false;
  const regionAlias={충북:"충청북",충남:"충청남",경북:"경상북",경남:"경상남",전남:"전라남",전북:"전라북"}; const textMatch=(value,knownText)=>!value||s.includes(value)||(!knownText&&f.unknown);
  if((!textMatch(f.region,n.region||u.address) && !(regionAlias[f.region] && s.includes(regionAlias[f.region])))||(f.group && (u.group?!u.group.includes(f.group):!textMatch(f.group,null)))||!textMatch(f.type,n.type))return false;
  if(f.district && !s.includes(f.district))return false;
  if(f.agency && f.agency!==n.agency || f.state && f.state!==Housing.phase(n))return false;
  if(f.move && !(u.moveType||u.allocation||(u.count===0&&u.reserve>0?"예비":"")).includes(f.move) || f.loan && (u.loanStatus||"확인 필요")!==f.loan)return false;
  const check=(value,threshold,min=false)=>threshold===""||threshold==null||(!Housing.natural(value)?!!f.unknown:min?value>=threshold:value<=threshold);
  return check(Housing.natural(u.area)?u.area/3.305785:null,f.area,true)&&
    check(u.count,f.count,true)&&check(u.deposit,f.deposit==null||f.deposit===""?null:f.deposit*10000)&&
    check(fin.capital,f.capital==null||f.capital===""?null:f.capital*10000)&&
    check(fin.subtotal,f.monthly==null||f.monthly===""?null:f.monthly*10000)&&
    (!(f.monthly!=="" && f.monthly!=null && fin.partial) || f.unknown);
}
function modal(title,html){$("#dialogtitle").textContent=title;$("#dialogbody").innerHTML=html;if(!$("#modal").open)$("#modal").showModal()}
$("#close").onclick=()=>$("#modal").close();$("#modal").addEventListener("click",e=>{if(e.target===$("#modal") && (e.clientX<e.target.getBoundingClientRect().left||e.clientX>e.target.getBoundingClientRect().right||e.clientY<e.target.getBoundingClientRect().top||e.clientY>e.target.getBoundingClientRect().bottom))e.target.close()});
const num=(key,label,value,opt={})=>'<label>'+esc(label)+'<input type="number" min="'+(opt.min??0)+'" '+(opt.max!=null?'max="'+opt.max+'"':'')+' step="'+(opt.step??"any")+'" name="'+key+'" value="'+esc(value)+'"></label>';
const inp=(key,label,value)=>'<label>'+esc(label)+'<input name="'+key+'" value="'+esc(value)+'"></label>';
const sel=(key,label,value,options)=>'<label>'+esc(label)+'<select name="'+key+'">'+options.map(x=>'<option value="'+esc(x)+'" '+(value===x?"selected":"")+'>'+esc(x||"전체")+'</option>').join("")+'</select></label>';
const box=(key,label,value)=>'<label><span><input type="checkbox" name="'+key+'" '+(value?"checked":"")+'> '+esc(label)+'</span></label>';
const frame=(body,label)=>'<form id="editor">'+body+'<div class="buttons"><button class="primary" type="submit">'+esc(label)+'</button></div></form>';
const facts=entries=>'<div class="facts">'+entries.map(([k,v])=>'<div class="fact"><small>'+esc(k)+'</small><strong>'+esc(display(v))+'</strong></div>').join("")+'</div>';
const chip=v=>'<span class="chip">'+esc(v)+'</span>';
function filterModal(){
  const f=filters,options=(field)=>["",...new Set(notices.map(x=>x[field]).filter(Boolean))];
  modal("검색 조건",frame('<div class="formgrid">'+sel("region","지역",f.region,["","서울","경기","인천","부산","대구","광주","대전","울산","세종","강원","충북","충남","전북","전남","경북","경남","제주"])+inp("district","시·군·구",f.district)+sel("agency","공급 기관",f.agency,options("agency"))+inp("type","주택 유형",f.type)+inp("group","공급 계층",f.group)+sel("state","신청 상태",f.state,["",...new Set(notices.map(Housing.phase))])+num("area","최소 전용면적 (평)",f.area)+num("deposit","최대 총 보증금 (만원)",f.deposit)+num("capital","최대 자기자본 (만원)",f.capital)+num("monthly","최대 월 부담 (만원)",f.monthly)+num("count","최소 신규 모집 (호)",f.count)+sel("move","입주 유형",f.move,["","신규","예비"])+sel("loan","대출 가능성",f.loan,["","가능","불가","확인 필요"])+box("unknown","조건 미확인 공고 포함",f.unknown)+box("previous","정정 전 공고도 표시",f.previous)+'</div>',"조건 적용"));
  $("#editor").onsubmit=e=>{e.preventDefault();filters=Object.fromEntries(new FormData(e.target));filters.unknown=e.target.elements.unknown.checked;filters.previous=e.target.elements.previous.checked;save("filters",filters);limit=48;$("#modal").close();render()};
}
function settings(){
  let p=profile,l=prefs;
  modal("내 설정",frame('<h3>대출 시뮬레이션</h3><p class="muted">비율·금리·한도는 가정값입니다. 신청일의 상품 요건과 은행 심사를 확인하세요.</p><p class="muted">주택도시기금 안내 확인일 2026년 11월 30일. 청년전용 버팀목의 기본 금리는 연 2.2~3.3%, 한도는 보증금의 80% 이내·최대 1.5억원입니다. 만 25세 미만 단독세대주는 최대 1.2억원이며 2025년 6월 27일 이전 계약 등의 예외는 공식 안내를 확인하세요.</p><div class="formgrid">'+num("ratio","대출 비율 (%)",l.ratio,{max:100})+num("rate","연 금리 (%)",l.rate)+num("productLimit","상품 한도 (원)",l.productLimit)+num("personalLimit","개인 대출 한도 (원)",l.personalLimit)+'</div>'+anchor("https://nhuf.molit.go.kr/FP/FP05/FP0502/FP05020302.jsp","청년전용 버팀목 공식 안내")+'<h3>신청 조건</h3><p class="muted">이 브라우저에만 저장합니다. 모르는 항목은 비워 두세요.</p><div class="formgrid">'+num("birthYear","출생연도",p.birthYear,{min:1900,max:new Date().getFullYear()})+inp("residence","거주 지역",p.residence)+inp("occupation","직업·학적",p.occupation)+sel("marriage","혼인 상태",p.marriage,["","미혼","기혼"])+sel("housing","주택 소유",p.housing,["","무주택","유주택"])+num("income","월 소득 (원)",p.income)+num("assets","자산 (원)",p.assets)+num("car","자동차 가액 (원)",p.car)+sel("subscription","청약통장",p.subscription,["","있음","없음"])+'</div>',"이 기기에 저장"));
  $("#editor").onsubmit=e=>{e.preventDefault();const data=Object.fromEntries(new FormData(e.target));for(const key of Object.keys(Housing.defaults)){prefs[key]=data[key]===""?Housing.defaults[key]:Number(data[key]);delete data[key]}profile=data;save("profile",profile);save("loan",prefs);$("#modal").close();render()};
}
function card(row){
  const {n,u,i}=row,phase=Housing.phase(n),warning=freshness(n);
  return '<article class="card"><div class="row"><div class="chips">'+chip(n.agency||"공식 공고")+'<span class="tag">'+esc(phase)+'</span>'+(/정정|수정/.test(n.title)?chip("정정"):"")+'</div><button data-fav="'+i+'" aria-label="관심 공고 '+(fav.has(agencyKey(n))?"해제":"저장")+'" aria-pressed="'+fav.has(agencyKey(n))+'">'+(fav.has(agencyKey(n))?"★":"☆")+'</button></div><h3><button class="titlebtn" data-detail="'+i+'">'+esc(n.title)+'</button></h3>'+(warning?'<small class="warning">'+esc(warning)+'</small>':'')+'<small>'+esc([u.complex,u.name,u.plan,u.group,u.address||n.region].filter(Boolean).join(" · ")||"단지 확인 필요")+'</small><div class="price"><div><small>총 보증금</small><strong>'+price(u.deposit)+'</strong></div><div><small>월세</small><strong>'+price(u.rent)+'</strong></div></div><footer><small>마감 '+esc(display(n.end))+'</small><button data-detail="'+i+'">상세 보기</button></footer></article>';
}
function detailModal(row){
  detail=row;const {n,u}=row,links=n.attachments||[],el=Housing.eligibility(n,u,profile),aurl=safeURL(n.applyUrl);
  const warning=freshness(n);
  modal(n.agency||"공식 모집공고",correction(n)+(warning?'<p class="panel warning">'+esc(warning)+'</p>':'')+'<p>'+chip(Housing.phase(n))+'</p><h2>'+esc(n.title)+'</h2><p>'+esc([u.complex,u.name,u.plan,u.group,u.address||n.region].filter(Boolean).join(" · "))+'</p><div class="buttons">'+anchor(n.url,"공식 공고 원문")+anchor(aurl||n.url,aurl?(n.applyLinkKind||"신청 페이지 열기"):"신청 안내 · 개별 공고로 이동",true)+'</div><h3>공급 조건</h3>'+facts([["총 보증금",won(u.deposit)],["월세",won(u.rent)],["관리비",won(u.maintenance)],["계약금",won(u.contractDeposit)],["전용면적",Housing.natural(u.area)?u.area+"㎡ · "+(u.area/3.305785).toFixed(1)+"평":null],["공급면적",Housing.natural(u.supplyArea)?u.supplyArea+"㎡":null],["신규 모집 호수",u.count],["예비입주자 모집 호수",u.reserve],["모집 구분",u.moveType||u.allocation||(u.count===0&&u.reserve>0?"예비입주자":null)],["공급 계층",u.group],["물량 합산",u.poolId||u.reserve>0?"계층·평형 간 합산 전 원문 확인":null],["전체 세대수",u.totalHouseholds],["공가",u.vacancies],["기존 대기자",u.existingReserve??u.waiting],["경쟁률",u.competition],["방 / 욕실",[display(u.rooms),display(u.baths)].join(" / ")],["준공",u.built],["지하철",u.station],["최대 거주기간",u.maxStay],["재계약 조건",u.renewal],["전세임대 지원한도",won(u.supportLimit)]])+'<h3>내 대출 시뮬레이션</h3><p class="muted">연 '+esc(prefs.rate)+'% · 대출 비율 '+esc(prefs.ratio)+'% · 은행 심사 필요</p><div id="simulation"></div><div id="conversion"></div><h3>공고 일정</h3>'+facts([["공고일",n.published],["정정일",n.revised],["접수 시작",n.applicationStartAt||n.start],["접수 마감",n.applicationEndAt||n.end],["서류대상 발표",n.documentResult||n.documentAnnouncement],["서류 제출",n.documentSubmission||[n.documentStart,n.documentEnd].filter(Boolean).join(" ~ ")],["당첨 발표",n.winnerDate||n.winner],["계약",n.contract||n.contractDate],["입주",n.moveIn]])+'<h3>신청 자격 · '+esc(el.verdict)+'</h3>'+(el.results.length?el.results.map(r=>'<p>'+esc(r.label)+' · '+(r.pass===null?"조건 확인 필요":r.pass?"조건 충족":"조건 미충족")+' '+anchor(r.source,"판정 근거")+'</p>').join(""):'<p class="muted">검증된 계층별 자격 기준이 없어 원문에서 소득·자산·무주택·순위·중복신청 규정을 확인해야 합니다.</p>')+'<h3>공식 자료</h3><div class="buttons">'+(links.map(a=>anchor(a.url,a.title||a.name||"첨부파일")).join("")||'<span class="muted">첨부파일은 공고 원문에서 확인하세요.</span>')+anchor(u.source,"임대조건 근거 페이지")+anchor(n.scheduleSource,"일정 근거 페이지")+anchor(u.floorplan,"공식 평면도")+anchor(u.photo,"공식 사진")+'</div><p class="muted">자료 근거 '+esc(u.source?"공식 임대조건 자료":"공고 원문")+' '+esc(u.page?"· "+u.page+"쪽":"")+'</p>');
  const sim=(d,option=u)=>{const f=Housing.finance(option,prefs,d);$("#simulation").innerHTML=f?facts([["전환 후 총 보증금",won(f.deposit)],["전환 후 월세",won(f.rent)],["대출금",won(f.loan)],["자기자본",won(f.capital)],["월 대출이자",won(f.interest)],[f.partial?"월 부담 소계 (관리비 미확인)":"월 부담 (확인된 비용)",won(f.subtotal)]]):'<p>공고에서 확인된 전환 범위를 확인하세요.</p>'};
  sim(0);
  if(Housing.natural(u.deposit)&&((Housing.natural(u.increaseRate)&&Housing.natural(u.maxDeposit))||(Housing.natural(u.decreaseRate)&&Housing.natural(u.minDeposit)))){
    $("#conversion").innerHTML='<div class="formgrid">'+num("delta","전환 보증금 증감 (원)",0,{min:(u.minDeposit??u.deposit)-u.deposit,max:(u.maxDeposit??u.deposit)-u.deposit,step:u.conversionStep||1})+'</div>';
    $('[name="delta"]').oninput=e=>sim(Number(e.target.value));
  }else if(Array.isArray(u.rentOptions)&&u.rentOptions.length){
    $("#conversion").innerHTML='<label>공식 보증금·월세 선택 <select id="rentoption">'+u.rentOptions.map((r,i)=>'<option value="'+i+'">'+won(r.deposit)+' / '+won(r.rent)+'</option>').join("")+'</select></label>';
    $("#rentoption").onchange=e=>sim(0,{...u,...u.rentOptions[Number(e.target.value)]});
  }else $("#conversion").textContent="보증금 전환 한도·전환율 확인 필요";
}
const titles={search:["공공임대주택 찾기","공식 모집공고에서 내 조건에 맞는 집을 찾아보세요."],saved:["관심 공고","이 기기에 저장한 공고와 모집 조건을 다시 확인하세요."],calendar:["마감 달력","한국 시간 기준으로 공고별 접수 마감일을 확인하세요."],status:["수집 현황","기관별 수집 결과와 마지막 성공 시각을 확인하세요."]};
function calendar(){
  const y=month.getUTCFullYear(),m=month.getUTCMonth(),first=new Date(Date.UTC(y,m,1)).getUTCDay(),last=new Date(Date.UTC(y,m+1,0)).getUTCDate();
  let cells=Array.from({length:first},()=>'<div class="day"></div>').join("");
  for(let d=1;d<=last;d++){const k=String(y)+"-"+String(m+1).padStart(2,"0")+"-"+String(d).padStart(2,"0");
    cells+='<div class="day"><strong>'+d+'</strong>'+notices.filter(n=>!n.supersededBy && n.end?.slice(0,10)===k).map(n=>'<button data-detail="'+rows.find(r=>r.n===n).i+'" title="'+esc(n.title)+'">'+esc(n.title)+'</button>').join("")+'</div>'}
  return '<div class="row"><h2>'+y+'년 '+(m+1)+'월</h2><div class="buttons"><button data-month="-1">이전 달</button><button data-month="1">다음 달</button></div></div><div class="calendar">'+["일","월","화","수","목","금","토"].map(d=>'<span class="weekday">'+d+'</span>').join("")+cells+'</div>';
}
function render(){
  if(map){map.close();map=null}
  document.querySelectorAll("nav button").forEach(b=>{b.classList.toggle("active",b.dataset.tab===tab);b.setAttribute("aria-current",b.dataset.tab===tab?"page":"false")});
  $("#heading").textContent=titles[tab][0];$("#intro").textContent=titles[tab][1];$("#filters").hidden=tab!=="search";$("#alerts").textContent="알림"+(logs.some(l=>!l.read)?" •":"");
  const content=$("#content");if(tab==="status"){
    content.innerHTML='<div class="row"><h2>기관별 수집 기록</h2><button id="refresh">다시 불러오기</button></div><p class="muted">아래 시각은 배포된 데이터의 수집 기록입니다. 클라우드 예약 실행 여부는 운영 워크플로 실행 이력에서 확인하세요.</p>'+sources.map(s=>{const stamp=s.updatedAt||s.lastSuccessAt,stale=stamp && Date.now()-Date.parse(stamp)>86400000;
      return '<article class="panel"><div class="row"><h3>'+esc(s.agency||s.name)+'</h3>'+chip(s.status||"상태 확인 필요")+'</div><p>마지막 성공 '+esc(date(stamp))+(stale?' · 24시간 이상 경과':'')+'</p><p>마지막 시도 '+esc(s.attemptedAt?date(s.attemptedAt):'별도 기록 없음')+'</p>'+ (s.message||s.error?'<p class="muted">'+esc(s.message||s.error)+'</p>':'')+'</article>'}).join("");$("#refresh").onclick=load;return;
  }
  if(tab==="calendar"){content.innerHTML=calendar();return}
  const f=filters;
  $("#chips").innerHTML=[f.region||"전국",f.district,f.agency,f.group,f.type,f.area?f.area+"평 이상":null,f.capital?"자기자본 "+Number(f.capital).toLocaleString()+"만원 이하":null,f.monthly?"월 "+f.monthly+"만원 이하":null,f.unknown?"미확인 포함":null].filter(Boolean).map(chip).join("");
  found=tab==="saved"?rows.filter(r=>fav.has(agencyKey(r.n))):rows.filter(passes);
  found.sort((a,b)=>sort==="verified" && Housing.natural(a.u.deposit)!==Housing.natural(b.u.deposit)?Number(Housing.natural(b.u.deposit))-Number(Housing.natural(a.u.deposit)):sort==="rent"?(a.u.rent??Infinity)-(b.u.rent??Infinity):sort==="end"?String(a.n.end||"9999").localeCompare(String(b.n.end||"9999")):String(b.n.published||"").localeCompare(String(a.n.published||"")));
  const count=new Set(found.map(r=>agencyKey(r.n))).size;
  const cards=found.length?'<div class="cards">'+found.slice(0,limit).map(card).join("")+(limit<found.length?'<button id="more">더 보기</button>':'')+'</div>':
    '<div class="panel empty"><h3>'+(loading?"공식 공고를 불러오는 중입니다":tab==="saved"?"저장한 공고가 없습니다":"조건에 맞는 공고가 없습니다")+'</h3><p>'+(tab==="saved"?"공고 카드의 별표를 눌러 관심 공고로 저장하세요.":notices.length?"검색 조건을 바꾸거나 전국 공고를 확인하세요.":"기관별 연결 및 수집 상태를 확인하세요.")+'</p>'+(tab==="search"?'<button data-action="'+(notices.length?"all":"sources")+'">'+(notices.length?"전국 공고 보기":"수집 현황 보기")+'</button>':'')+'</div>';
  content.innerHTML='<div class="row"><h2>'+(tab==="saved"?"저장한 공고":"검색 결과")+' <span>'+count+'</span><small>건'+(found.length>count?" · 공급 조건 "+found.length+"개":"")+'</small></h2><div class="seg"><button data-view="list" class="'+(view==="list"?"on":"")+'">목록</button><button data-view="map" class="'+(view==="map"?"on":"")+'">지도</button><select aria-label="정렬" id="sort"><option value="verified">임대조건 확인순</option><option value="recent">최신 공고순</option><option value="end">마감 임박순</option><option value="rent">월세 낮은순</option></select></div></div>'+(view==="map"?'<div class="mapwrap">'+cards+'<div class="map" id="map" aria-label="공고 단지 지도"></div></div>':cards);
  $("#sort").value=sort;$("#sort").onchange=e=>{sort=e.target.value;render()};if($("#more"))$("#more").onclick=()=>{limit+=48;render()};
  if(view==="map")map=mountMap($("#map"),found,row=>detailModal(row),price);
}
function all(){filters={unknown:true};save("filters",filters);$("#q").value="";limit=48;render()}
$("#reset").onclick=all;$("#filter").onclick=filterModal;$("#settings").onclick=settings;$("#q").oninput=()=>{limit=48;render()};
$("#alerts").onclick=()=>{
  const selected=notices.filter(n=>fav.has(agencyKey(n)));
  const calendar=DeadlineCalendar.build(selected);
  const tools='<h3>관심 공고 마감 알림</h3><p>마감이 확인된 관심 공고 '+calendar.count+'건을 기기 캘린더로 가져올 수 있습니다. 시각이 확인된 공고는 24시간 전, 날짜만 공개된 공고는 종일 일정으로 전날 오전 9시(한국 시간)에 알림을 설정합니다.</p><button id="downloadCalendar" '+(!calendar.count?"disabled":"")+'>관심 공고 캘린더 받기 (.ics)</button><p class="muted">파일을 열어 캘린더에 추가하고 기기 알림을 허용하세요. 사이트를 닫아도 캘린더 앱이 알립니다. 이미 지난 알림 시각, 기기 권한, 캘린더 앱 정책에 따라 알림이 생략될 수 있습니다. 정정·취소 시 기존 일정을 확인하고 다시 가져오세요.</p><h3>신규·변경 공고 구독</h3><a class="link" href="./notices.atom">Atom 피드 열기</a><p class="muted">피드 주소를 리더에 등록하면 리더가 설정한 주기로 새 항목을 확인합니다.</p>';
  modal("공고 알림",tools+'<h3>이 기기의 알림</h3><p class="muted">앱을 열거나 열린 화면을 갱신하면 신규·변경 공고와 3일 안에 마감하는 관심 공고를 확인합니다.</p>'+ (logs.length?logs.map(l=>'<div class="panel"><strong>'+esc(l.kind)+'</strong><p>'+esc(l.title)+'</p><small>'+esc(date(l.at))+'</small></div>').join(""):'<p>아직 새 알림이 없습니다.</p>'));
  $("#downloadCalendar").onclick=()=>{
    const blob=new Blob([calendar.text],{type:"text/calendar;charset=utf-8"});
    const url=URL.createObjectURL(blob),link=document.createElement("a");
    link.href=url;link.download="jipjari-deadlines.ics";document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
  };
  logs.forEach(l=>l.read=true);save("alerts",logs);$("#alerts").textContent="알림";
};
document.addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;
  if(b.dataset.tab){tab=b.dataset.tab;limit=48;render()}
  if(b.dataset.view){view=b.dataset.view;render()}
  if(b.dataset.detail!==undefined){const r=rows[Number(b.dataset.detail)];if(map&&Housing.known(r.u.lat)&&Housing.known(r.u.lng))map.focus(r.u.lat,r.u.lng);detailModal(r)}
  if(b.dataset.fav!==undefined){const k=agencyKey(rows[Number(b.dataset.fav)].n);if(fav.has(k))fav.delete(k);else fav.add(k);save("favorites",[...fav]);render()}
  if(b.dataset.month){month.setUTCMonth(month.getUTCMonth()+Number(b.dataset.month));render()}
  if(b.dataset.action==="all")all();if(b.dataset.action==="sources"){tab="status";render()}
});
function updateAlerts(){
  const prev=read("seen",null),next={...prev},now=new Date(),day=Housing.day(now);
  const add=(kind,n,key)=>{if(!logs.some(l=>l.key===key))logs.unshift({kind,title:n.title,key,at:now.toISOString(),read:false})};
  for(const n of notices){const id=agencyKey(n),signature=JSON.stringify([n.title,n.status,n.start,n.end,n.revised,n.hash||n.contentHash,n.supersededBy,n.units,n.attachments]);
    if(!n.supersededBy && prev && !prev[id])add("신규 공고",n,"new:"+id);
    else if(prev && prev[id]!==signature)add("공고 변경",n,"change:"+id+":"+now.toISOString());
    next[id]=signature;
    const days=n.end?(Date.parse(n.end.slice(0,10)+"T00:00:00Z")-Date.parse(day+"T00:00:00Z"))/86400000:null;
    if(!n.supersededBy && !n.detailStale && fav.has(id)&&days!==null&&days>=0&&days<=3&&Housing.phase(n)!=="취소")add("관심 공고 마감 "+(days?"D-"+days:"당일"),n,"end:"+id+":"+n.end+":"+day);
  }
  logs=logs.slice(0,100);save("seen",next);save("alerts",logs);
}
let reading=false;
async function load(){
  if(reading)return;reading=true;const collected=[],states=[];
  try {
    await Promise.all([["lh","LH"],["others","SH · GH · HUG · 마이홈 · 서울시"]].map(async ([file,label])=>{
      let data,issue;
      try{const response=await fetch("./"+file+".json",{cache:"no-cache"});if(!response.ok)throw Error("HTTP "+response.status);data=await response.json();if(!Array.isArray(data.notices))throw Error("형식 오류");save("snapshot-"+file,data)}
      catch(err){issue=String(err.message);data=read("snapshot-"+file,null)}
      if(data){
        collected.push(...data.notices.filter(n=>n&&n.title&&safeURL(n.url)));
        const statuses=Array.isArray(data.sources)&&data.sources.length?data.sources:[{agency:label,status:data.detailErrors?.length?"목록 수집 · 일부 상세 실패":(data.status||(data.updatedAt?"목록 수집 기록 있음":"성공 기록 없음")),message:data.detailErrors?.length?"상세 조회 실패 "+data.detailErrors.length+"건":null,attemptedAt:data.attemptedAt||null,updatedAt:data.updatedAt}];
        states.push(...statuses.map(s=>({...s,status:issue?"오프라인 · 저장본":s.status,message:issue||s.message})));
      }else states.push({agency:label,status:"불러오기 실패",message:issue});
    }));
    notices=[...new Map(collected.map(n=>[agencyKey(n),n])).values()];sources=states.sort((a,b)=>String(a.agency).localeCompare(String(b.agency)));
    rows=[];for(const n of notices){for(const u of (n.units?.length?n.units:[{}]))rows.push({i:rows.length,n,u})}
    updateAlerts();
  }finally{reading=false;loading=false;render()}
}
render();load();setInterval(()=>{if(!document.hidden)load()},30*60*1000);
if("serviceWorker" in navigator)navigator.serviceWorker.register("./sw.js").catch(()=>{});





