# 공용 부품 라이브러리
- 폴더 `<order_mpn>/`에 `<mpn>.step`, `<mpn>.dxf`, `<mpn>.dims.yaml` 세 파일이 모두 있어야 쓴다 (D21).
- 등록은 `check_pcb_part.register()`로만 한다: 데이터시트 쪽 번호·패드 중심·DXF 일치 검사를 통과해야 복사된다.
- 부품 원점 = 패드 패턴 중심, Z=0 = PCB 윗면, 단위 mm. 형식은 `shared/contracts/pcb_part.md`.
- STEP은 원본 우선 (MECH-S23): KiCad 라이브러리 → 제조사 파일을 웹에서 먼저 찾고, 없을 때만 데이터시트 치수로 만든다. 제조사 원본은 `<order_mpn>/_vendor/`에 그대로 두고, 랜드 패턴 원점·방향으로 옮긴 결과를 `<mpn>.step`으로 쓴다(변환식은 dims.yaml에 기록).
- Molex STEP 받는 법: 제품 페이지(`https://www.molex.com/en-us/products/part-detail/<품번>`) → 3D Model → STEP AP242. 버튼이 안 되면 페이지 안에서 `/bin/molex/traceparts/cad-request?partFamilyCode=<90-...>&cadFormatId=659&partNumber=<품번>&cadFormatName=STEP%20AP242`의 `downloadLink`(ZIP)를 받는다.
- 배터리 1.25 피치 커넥터는 PART-S13: 수직 `530470210`, 앵글 `530480210` (둘 다 Molex 원본 STEP, 2026-12-11).
