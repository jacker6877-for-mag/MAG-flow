# 공용 부품 라이브러리
- 폴더 `<order_mpn>/`에 `<mpn>.step`, `<mpn>.dxf`, `<mpn>.dims.yaml` 세 파일이 모두 있어야 쓴다 (D21).
- 등록은 `check_pcb_part.register()`로만 한다: 데이터시트 쪽 번호·패드 중심·DXF 일치 검사를 통과해야 복사된다.
- 부품 원점 = 패드 패턴 중심, Z=0 = PCB 윗면, 단위 mm. 형식은 `shared/contracts/pcb_part.md`.
