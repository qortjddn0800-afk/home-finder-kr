"""Reviewed PDF transcription. Money is stored in won; quantities share a pool ID."""
PDF_ID = "69547465"
PDF_URL = f"https://apply.lh.or.kr/lhapply/lhFile.do?fileid={PDF_ID}"
DIGEST = "d569e5f47fd7d3992675ed2c8fab30fc23f36b7d9cfcf30758f78b6bc6a95acf"
PAN_ID = "2015122300021131"
SCHEDULE = dict(start="2026-11-30T10:00:00+09:00", end="2026-12-01T17:00:00+09:00",
    documentResult="2026-12-04 17:00 이후", documentSubmission="2026-12-07 ~ 2026-12-11", winnerDate="2027-03-26 17:00 이후",
    applicationStartAt="2026-11-30T10:00:00+09:00", applicationEndAt="2026-12-01T17:00:00+09:00",
    documentAnnouncement="2026-12-04", documentStart="2026-12-07", documentEnd="2026-12-11",
    winner="2027-03-26", scheduleSource=PDF_URL+"#page=15", contract=None, moveIn=None)
FAMILY = "신혼부부·한부모가족"
Y0, Y1 = "청년(소득 없음)", "청년(소득 있음)"
# complex, type, area, pool, reserve, existing, page, rent variants:
# group, deposit in thousand won, contract deposit in thousand won, monthly won,
# maximum increase/decrease in million won (PDF pp. 3–4)
ROWS = [
 ("서울삼전","26",26.21,"26",10,0,3,[(FAMILY,84400,4220,351660,42,70)]),
 ("서울삼전","41",41.39,"41",10,0,3,[(FAMILY,120400,6020,501660,60,101)]),
 ("강동천호","36B",36.33,"36B",10,0,3,[(Y0,102340,5117,383770,46,87),(Y1,108360,5418,406350,48,92),(FAMILY,120400,6020,451500,54,102)]),
 ("LH수서1","14A",14.69,"14A",100,10,3,[("대학생",49300,2465,172550,20,42),("청년",52200,2610,182700,21,44)]),
 ("LH수서1","26A",26.54,"26A",30,0,3,[("주거급여수급자",78600,3930,275100,33,67)]),
 ("LH수서1","36A",36.84,"36A·B",30,4,3,[(Y0,119340,5967,417690,50,102),(Y1,126360,6318,442260,53,108),(FAMILY,140400,7020,491400,58,120)]),
 ("LH수서1","36B",36.60,"36A·B",30,4,3,[(Y0,119340,5967,417690,50,102),(Y1,126360,6318,442260,53,108),(FAMILY,140400,7020,491400,58,120)]),
 ("LH수서1","44A",44.89,"44A",10,33,3,[(FAMILY,175600,8780,614600,73,150)]),
 ("LH수서2","14A",14.69,"14A",50,25,3,[("대학생",49300,2465,172550,20,42),("청년",52200,2610,182700,21,44)]),
 ("LH수서2","26A",26.54,"26A",10,1,4,[(Y0,89080,4454,311780,37,76),(Y1,94320,4716,330120,39,80)]),
 ("LH수서2","26B",26.54,"26B",30,0,4,[("고령자(주거약자)",99560,4978,348460,41,85)]),
 ("LH수서2","36A",36.84,"36A",70,17,4,[(Y0,122740,6137,429590,51,105),(Y1,129960,6498,454860,54,111),(FAMILY,144400,7220,505400,60,123)]),
 ("LH수서2","36B",36.60,"36B",20,5,4,[(Y0,120700,6035,422450,50,103),(Y1,127800,6390,447300,53,109),(FAMILY,142000,7100,497000,59,121)]),
 ("LH수서2","44A",44.89,"44A",5,42,4,[(FAMILY,176000,8800,616000,73,150)]),
 ("LH수서2","44C",44.66,"44C",5,14,4,[(FAMILY,170000,8500,595000,71,145)])]
BUILDINGS = {"서울삼전":"서울삼전 행복주택","강동천호":"강동천호 행복주택",
             "LH수서1":"수서역세권 A1BL 행복주택","LH수서2":"수서역세권 A2BL 행복주택"}

def offers(buildings):
    result = []
    for name, typ, area, pool, reserve, existing, page, variants in ROWS:
        if typ == "14A":
            # PDF p5 assigns the student rate to youth without earnings.
            variants = [variants[0], (Y0,*variants[0][1:]), (Y1,*variants[1][1:])]
        for group, dep, contract, rent, increase, decrease in variants:
            floor_id={"서울삼전":"69535348","강동천호":"69535345","LH수서1":"69535341","LH수서2":"69535343"}[name]
            rules = []
            if group.startswith("청년"):
                rules = [dict(field=field,op="eq",value=value,label=label,source=PDF_URL+"#page=9")
                         for field,value,label in [("marriage","미혼","공고일 현재 혼인 중이 아닐 것"),("housing","무주택","공고일 현재 신청자 본인이 무주택자일 것")]]
            result.append(dict(buildings[BUILDINGS[name]], name=name+" "+typ, complex=name, unitType=typ,
                rules=rules,rulesComplete=False,moveType="예비",waiting=existing,upRate=6.0,downRate=3.5,
                totalHouseholds={"강동천호":94,"LH수서1":830,"LH수서2":1080,"서울삼전":40}[name],
                maxStay="20년" if "고령자" in group or "수급자" in group else "10~14년" if group==FAMILY else "10년",
                floorplan="https://apply.lh.or.kr/lhapply/lhFile.do?fileid="+floor_id,
                group=group, area=area, deposit=dep*1000, rent=rent, count=0, reserve=reserve,
                poolId=PAN_ID+":"+name+":"+pool, existingReserve=existing, contractDeposit=contract*1000,
                source=PDF_URL+"#page="+str(page), page=page, managementFee=None, fee=None,
                minDeposit=dep*1000-decrease*1000000, maxDeposit=dep*1000+increase*1000000,
                increaseRate=6.0, decreaseRate=3.5, conversionStep=1000000,conversionRentFloorStep=10))
    return result

