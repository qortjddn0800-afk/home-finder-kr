"use strict";
const DeadlineCalendar = (() => {
  const encoder=new TextEncoder();
  const stamp=date=>date.toISOString().replace(/[-:]/g,"").replace(/\.\d{3}Z$/,"Z");
  const clean=value=>String(value??"").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g,"")
    .replace(/\\/g,"\\\\").replace(/\r\n|\r|\n/g,"\\n").replace(/,/g,"\\,").replace(/;/g,"\\;");
  // RFC 5545 folds at 75 octets, including the continuation line's leading space.
  function fold(line){
    let result="",bytes=0;
    for(const char of line){const length=encoder.encode(char).length;
      if(bytes+length>75){result+="\r\n ";bytes=1}result+=char;bytes+=length;
    }
    return result;
  }
  function deadline(notice,now=new Date()){
    if(notice.supersededBy || notice.detailStale || /취소|철회|cancel|마감|종료|closed/i.test(notice.status||""))return null;
    const end=notice.applicationEndAt||notice.end||"";
    if(/^\d{4}-\d{2}-\d{2}$/.test(end)){
      const epoch=Date.parse(end+"T00:00:00Z");if(!Number.isFinite(epoch)||new Date(epoch).toISOString().slice(0,10)!==end)return null;
      const kstToday=new Date(now.getTime()+9*3600000).toISOString().slice(0,10);
      if(end<kstToday)return null;
      return {start:"DTSTART;VALUE=DATE:"+end.replace(/-/g,""),alarm:"TRIGGER;VALUE=DATE-TIME:"+stamp(new Date(epoch-24*3600000)),note:"마감 시각 미공개 · 종일 일정, 전날 오전 9시(한국 시간) 알림"};
    }
    if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})$/.test(end))return null;
    const time=new Date(end);if(!Number.isFinite(+time)||time<=now)return null;
    return {start:"DTSTART:"+stamp(time),alarm:"TRIGGER:-PT24H",note:"접수 마감 시각 기준 24시간 전 알림"};
  }
  function build(notices,now=new Date()){
    const lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Jipjari//Housing Deadlines//KO","CALSCALE:GREGORIAN"];
    let count=0;const seen=new Set();
    for(const notice of notices){
      const when=deadline(notice,now);if(!when)continue;
      const key=encodeURIComponent(notice.agency||"")+"-"+encodeURIComponent(notice.id||notice.url);
      if(seen.has(key))continue;seen.add(key);count++;
      lines.push("BEGIN:VEVENT","UID:"+key+"@jipjari.home-finder","DTSTAMP:"+stamp(now),when.start,
        "SUMMARY:"+clean("접수 마감 · "+notice.title),"DESCRIPTION:"+clean(when.note+"\n"+notice.url));
      if(/^https:\/\/[^\s]+$/.test(notice.url||""))lines.push("URL:"+notice.url);
      lines.push("TRANSP:TRANSPARENT","BEGIN:VALARM",when.alarm,"ACTION:DISPLAY",
        "DESCRIPTION:"+clean("공공임대 신청 마감 · "+notice.title),"END:VALARM","END:VEVENT");
    }
    lines.push("END:VCALENDAR");
    return {count,text:lines.map(fold).join("\r\n")+"\r\n"};
  }
  return {build,deadline};
})();
if(typeof module!=="undefined")module.exports=DeadlineCalendar;
