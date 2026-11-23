# Приборы Ил-18 — источники (этап D)

Статус: 33 из 165 мест панели работают в SASL3; графика FS9 извлечена для 150 из 165.

Панель 4096×4096 (`PANEL_SCALE = 2`): слои STT рисуются почти в исходном разрешении. Координаты ниже — в единицах раскладки 2048.

## Что берём и откуда

| Источник | Что даёт | Как используем |
|---|---|---|
| FS9 STT `STT_IL18_V2_1.gau`, `IL18.gau`, `STT_Baro_2`, `STT_Clock_IL`, `STT_IL62_*`, `STT_RV5m_UVID`, `STT_ARK11`, `groza_154` (C-приборы, PE DLL) | высококачественные слои 150–570 px: корпус, шкала, ночная шкала, стрелки, барабаны, стекло | `tools/fs9_gauges.py` достаёт RT_BITMAP и структуры элементов (тип, положение, ось стрелки, порядок отрисовки) → `images/fs9/` + `core/fs9_gauge_data.lua` |
| FS9 XML-приборы (папки `an12`, `il-38`, `76`, `104A`, `tu-124`, `ICON`) | BMP-слои и таблицы `<Nonlinearity>` | тот же инструмент, таблица `nl` идёт в каталог |
| An-24RV-CE (GPLv3) | логика КУС, ВД-10, ВАР-30, АГД, ЭУП, АРК-11, КУРС-МП, НАС-1, РСБН, АП-28, топливо, электрика | образец архитектуры и логики `*_logic`; графику не берём — у Ан-24 другие приборы и формат 2048 |
| Tu-154M-CE (GPLv3) | ПКП/ПНП, АГР, УВИД, РВ-5, УСВП, электрика 27/115/36 В | логика для навигационных и электрических систем (этап E) |

Законы «значение → угол» C-приборов зашиты в коде DLL (callback), таблиц нет — шкалы сняты по картинке
(сетка углов поверх циферблата, `face_grid`), проверены на рендере (`tools/sasl_render.lua` + `tools/drawlist_render.py`).
Для XML-приборов таблица берётся из XML, где она верна (ИТЭ-2Т — снята заново: в XML грубая).

**Права.** Графика STT не имеет лицензии в комплекте (автор в readme не указан). Для личного использования
и разработки — нормально; перед публичным релизом нужно разрешение авторов STT (тот же статус, что у модели FS9).

## Компонент

`components/fs9_gauge.lua` рисует любой прибор каталога в его прямоугольнике панели, сохраняя порядок и геометрию слоёв FS9.
Модуль прибора задаёт только «драйверы» слоёв: `angle` (стрелки), `value` (XML-таблица), `dx/dy + clip` (барабаны, ленты,
подвижная шкала АГД), `rot` (шарик ЭУП), `show` (лампы).

## Все места панели

| Текстура | Прибор FS9 | SASL x,y w×h (2048) | Графика | Модуль |
|---|---|---|---|---|
| $_GAU1 | `STT_IL18_V2_1!Strelki_PP_Key` | 635,1721 19x42 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL18_V2_1!pan_ap_p` | 672,1727 40x30 | C .gau, 1 layers |  |
| $_GAU1 | `STT_IL18_V2_1!NAS_1_skor_snos` | 555,1424 107x109 | C .gau, 9 layers |  |
| $_GAU1 | `STT_IL18_V2_1!FlapsInd` | 6,1277 107x109 | C .gau, 3 layers | `flaps_ind_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!pan_ap_p` | 794,2011 40x30 | C .gau, 1 layers |  |
| $_GAU1 | `STT_IL18_V2_1!AZS_Probl` | 741,2008 22x35 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL18_V2_1!AZS_PVD` | 763,2008 22x35 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL18_V2_1!Tablo10` | 905,1790 90x110 | C .gau, 13 layers |  |
| $_GAU1 | `STT_IL18_V2_1!Tablo6` | 905,1904 90x85 | C .gau, 9 layers |  |
| $_GAU1 | `STT_IL18_V1_31!AZS_ADF_1` | 740,1972 22x35 | — |  |
| $_GAU1 | `STT_IL18_V1_31!AZS_ADF_2` | 763,1972 22x35 | — |  |
| $_GAU1 | `STT_IL18_V2_1!SPU_Pult` | 0,1875 153x163 | C .gau, 5 layers |  |
| $_GAU1 | `STT_IL18_V2_1!RSBN_NKP_4` | 745,1702 152x152 | C .gau, 12 layers |  |
| $_GAU1 | `STT_Baro_2_V1_0!Altimeter` | 314,1584 115x135 | C .gau, 11 layers | `vd10_3d` ✔ |
| $_GAU1 | `STT_Baro_2_V1_0!VAR_30` | 312,1460 118x118 | C .gau, 3 layers | `var_30_3d` ✔ |
| $_GAU1 | `STT_IL62_N_V1_03!KUS_700_1100` | 434,1606 118x113 | C .gau, 5 layers | `kus_730_1100_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!PP_1_PM` | 557,1543 176x176 | C .gau, 11 layers |  |
| $_GAU1 | `STT_IL18_V2_1!EUP_R` | 436,1490 107x109 | C .gau, 6 layers | `eup_53_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!ATT_AGD_1` | 859,1497 160x160 | C .gau, 9 layers | `agd_1_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!RV_UM` | 740,1582 113x113 | C .gau, 4 layers | `rv_um_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!MACH_Indicator` | 3,1393 107x103 | C .gau, 5 layers | `ms_1_3d` ✔ |
| $_GAU1 | `ICON!tablo_omi` | 900,1663 86x122 | XML, 1 layers |  |
| $_GAU1 | `STT_IL62_V1_39!BrakeMan_L` | 115,1551 60x60 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL62_V1_39!BrakeMan_S` | 113,1487 60x60 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL62_V1_39!BrakeMan_P` | 113,1424 60x60 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL18_V2_1!DME` | 668,1441 96x95 | C .gau, 7 layers |  |
| $_GAU1 | `an12!ite12` | 316,1883 155x155 | XML, 4 layers | `ite_2t_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!Tablo_P` | 792,1963 105x39 | C .gau, 6 layers |  |
| $_GAU1 | `An12zh!APU_4` | 635,1769 99x95 | — |  |
| $_GAU1 | `An12zh!APU_3` | 782,1862 99x95 | — |  |
| $_GAU1 | `An12zh!APU_1` | 574,1903 99x95 | — |  |
| $_GAU1 | `An12zh!APU_2` | 677,1871 99x95 | — |  |
| $_GAU1 | `IL18!Fuel_Selector` | 471,1942 99x95 | C .gau, 4 layers |  |
| $_GAU1 | `IL18!Fuelmeter_Left` | 316,1724 155x155 | C .gau, 3 layers | `fuel_meter_3d` ✔ |
| $_GAU1 | `IL18!Fuelmeter_Right` | 472,1724 155x155 | C .gau, 3 layers | `fuel_meter_3d` ✔ |
| $_GAU1 | `IL18!Fuel_Manager` | 709,1979 16x15 | C .gau, 1 layers |  |
| $_GAU1 | `NN_TC_154m_25!KLN_icon` | 832,2011 190x31 | — |  |
| $_GAU1 | `IL18!Middle_tablo` | 254,1237 760x179 | C .gau, 30 layers |  |
| $_GAU1 | `STT_IL18_V2_1!UPRT_2_34` | 157,1883 155x155 | C .gau, 5 layers | `uprt_2_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!UPRT_2_12` | 2,1716 155x155 | C .gau, 5 layers | `uprt_2_3d` ✔ |
| $_GAU1 | `il-38!ev1` | 5,1523 99x95 | XML, 2 layers | `iv_41_3d` ✔ |
| $_GAU1 | `il-38!ev2` | 2,1618 99x95 | XML, 2 layers | `iv_41_3d` ✔ |
| $_GAU1 | `il-38!ev3` | 106,1617 99x95 | XML, 2 layers | `iv_41_3d` ✔ |
| $_GAU1 | `il-38!ev4` | 208,1623 99x95 | XML, 2 layers | `iv_41_3d` ✔ |
| $_GAU1 | `an12!ite34` | 158,1725 155x155 | XML, 4 layers | `ite_2t_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!GearInd` | 139,1355 109x62 | C .gau, 11 layers | `gear_ind_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!EMI_3R_Eng1` | 130,1241 105x107 | C .gau, 7 layers | `emi_3r_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!EMI_3R_Eng2` | 9,1167 104x105 | C .gau, 7 layers | `emi_3r_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!EMI_3R_Eng3` | 130,1128 107x107 | C .gau, 7 layers | `emi_3r_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!EMI_3R_Eng4` | 8,1054 106x107 | C .gau, 7 layers | `emi_3r_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!IKM_Ind_12` | 241,1104 113x126 | C .gau, 6 layers | `ikm_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!IKM_Ind_2` | 370,1104 112x125 | C .gau, 6 layers | `ikm_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!RTMS_1` | 500,1096 123x134 | C .gau, 6 layers | `rtms_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!RTMS_2` | 628,1096 123x134 | C .gau, 6 layers | `rtms_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!RTMS_3` | 755,1096 123x134 | C .gau, 6 layers | `rtms_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!RTMS_4` | 882,1096 123x134 | C .gau, 6 layers | `rtms_3d` ✔ |
| $_GAU1 | `STT_Clock_IL_V1_0!Clock` | 128,1034 94x87 | C .gau, 11 layers | `achs_1_3d` ✔ |
| $_GAU1 | `STT_IL18_V2_1!Tablo_V1` | 770,1418 161x72 | C .gau, 4 layers |  |
| $_GAU1 | `STT_IL18_V2_1!Tablo_V2` | 406,1422 144x55 | C .gau, 4 layers |  |
| $_GAU1 | `STT_IL18_V2_1!Tablo_V3` | 240,1042 144x50 | C .gau, 4 layers |  |
| $_GAU1 | `IL18!Lamp_eng1_generator` | 932,1076 18x18 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Lamp_eng2_generator` | 951,1076 18x18 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Lamp_eng3_generator` | 970,1076 18x18 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Lamp_eng4_generator` | 990,1076 18x18 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Tumbler_eng1_generator` | 724,1027 45x69 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Tumbler_eng2_generator` | 777,1027 45x69 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Tumbler_eng3_generator` | 829,1027 45x69 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!Tumbler_eng4_generator` | 882,1027 45x69 | C .gau, 2 layers |  |
| $_GAU1 | `IL18!A_Engine1_generator` | 408,1026 66x68 | C .gau, 4 layers |  |
| $_GAU1 | `IL18!A_Engine2_generator` | 484,1026 66x68 | C .gau, 4 layers |  |
| $_GAU1 | `IL18!A_Engine3_generator` | 560,1026 66x68 | C .gau, 4 layers |  |
| $_GAU1 | `IL18!A_Engine4_generator` | 632,1026 66x68 | C .gau, 4 layers |  |
| $_GAU1 | `STT_IL18_V2_1!CGV_key` | 697,1972 22x35 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL18_V2_1!Strelki_PP_Key` | 718,1973 22x35 | C .gau, 3 layers |  |
| $_GAU1 | `STT_IL18_V2_1!pan_ap_p` | 451,1380 359x30 | C .gau, 1 layers |  |
| $_GAU1 | `18Copilot!Copilot` | 0,2047 1x1 | — |  |
| $_GAU1 | `tu-124!ppda-s` | 183,1484 116x116 | XML, 7 layers |  |
| $_GAU1 | `104A!UP-4G_force` | 763,1491 88x86 | XML, 4 layers |  |
| $_GAU2 | `IL18!TG_oborot` | 1188,1772 104x103 | C .gau, 3 layers |  |
| $_GAU2 | `IL18!TG_temper` | 1296,1792 87x84 | C .gau, 4 layers |  |
| $_GAU2 | `IL18!Bort_bus` | 1087,1808 97x70 | C .gau, 2 layers |  |
| $_GAU2 | `IL18!TG_toplivomer` | 1387,1805 70x70 | C .gau, 4 layers |  |
| $_GAU2 | `IL18!TG_panel` | 1088,1881 412x167 | C .gau, 14 layers |  |
| $_GAU2 | `IL18!Engines_zapusk` | 1501,1718 547x330 | C .gau, 18 layers |  |
| $_GAU2 | `IL18!A_GS24` | 1425,1731 70x70 | C .gau, 4 layers |  |
| $_GAU2 | `IL18!Tumbler_GS24A` | 1465,1849 20x27 | C .gau, 2 layers |  |
| $_GAU2 | `STT_IL18_V2_1!KS6_Pult` | 1700,1273 100x313 | C .gau, 8 layers |  |
| $_GAU2 | `STT_IL18_V2_1!NAS_1_LBU` | 1576,1449 120x119 | C .gau, 6 layers |  |
| $_GAU2 | `STT_IL18_V2_1!NAS_1_V_koordinat` | 1154,1563 150x142 | C .gau, 5 layers |  |
| $_GAU2 | `STT_IL18_V2_1!NAS_1_S_V_koordinat` | 1027,1315 140x134 | C .gau, 8 layers |  |
| $_GAU2 | `STT_IL18_V2_1!NAS_1_skor_snos` | 1033,1577 120x119 | C .gau, 9 layers |  |
| $_GAU2 | `STT_IL18_V2_1!NAS_1_Ugol_Karty` | 1029,1453 120x119 | C .gau, 4 layers |  |
| $_GAU2 | `STT_IL18_V2_1!NAS_SK_Key` | 1217,1742 12x25 | C .gau, 3 layers |  |
| $_GAU2 | `STT_IL18_V2_1!UGA_1U` | 1452,1449 120x119 | C .gau, 6 layers |  |
| $_GAU2 | `STT_baro_2_V1_0!KUS_1200` | 1429,1586 120x119 | C .gau, 4 layers |  |
| $_GAU2 | `STT_Baro_2_V1_0!Altimeter_2` | 1306,1559 120x146 | C .gau, 11 layers | `vd10_3d` ✔ |
| $_GAU2 | `STT_Baro_2_V1_0!VAR_30` | 1550,1585 120x120 | C .gau, 3 layers | `var_30_3d` ✔ |
| $_GAU2 | `STT_IL18_V2_1!USH` | 1169,1277 284x283 | C .gau, 6 layers |  |
| $_GAU2 | `STT_IL18_V2_1!USH_key_1` | 1232,1742 12x25 | C .gau, 3 layers |  |
| $_GAU2 | `STT_IL18_V2_1!USH_key_2` | 1252,1742 12x25 | C .gau, 3 layers |  |
| $_GAU2 | `STT_Clock_IL_V1_0!Clock` | 1669,1586 130x120 | C .gau, 11 layers | `achs_1_3d` ✔ |
| $_GAU2 | `STT_IL18_V2_1!KPPM_Key` | 1807,1566 150x147 | C .gau, 8 layers |  |
| $_GAU2 | `STT_IL18_V2_1!AdfInd_1` | 1345,1711 70x70 | C .gau, 3 layers |  |
| $_GAU2 | `STT_IL18_V2_1!AmbTemp` | 1587,1333 100x100 | C .gau, 3 layers |  |
| $_GAU2 | `STT_IL18_V2_1!Dalnomer` | 1270,1711 70x70 | C .gau, 7 layers |  |
| $_GAU2 | `STT_IL18_V2_1!AdfInd_2` | 1113,1713 70x70 | C .gau, 3 layers |  |
| $_GAU2 | `STT_IL18_V2_1!AP_Pult_X` | 1804,1295 190x268 | C .gau, 16 layers |  |
| $_GAU2 | `IL18!Accumulator` | 1867,1048 40x70 | C .gau, 2 layers |  |
| $_GAU2 | `IL18!V_selector` | 1820,1140 133x124 | C .gau, 2 layers |  |
| $_GAU2 | `IL18!A_akk` | 1920,1041 75x75 | C .gau, 4 layers |  |
| $_GAU2 | `IL18!Voltmetr` | 1966,1195 75x74 | C .gau, 4 layers |  |
| $_GAU2 | `tu-124!ppda-s` | 1457,1326 117x114 | XML, 7 layers |  |
| $_GAU2 | `tu-124!ppd_check` | 1790,1635 10x10 | XML, 1 layers |  |
| $_GAU2 | `tu-124!rsbn` | 1035,1050 416x218 | XML, 12 layers |  |
| $_GAU2 | `tu-124!rsbn_srp` | 1458,1060 337x208 | XML, 12 layers |  |
| $_GAU2 | `tu-124!rsbn_ang` | 1460,1279 31x33 | — |  |
| $_GAU2 | `tu-124!rsbn_app` | 1505,1280 31x31 | — |  |
| $_GAU2 | `tu-124!rsbn_leave` | 1595,1280 31x31 | — |  |
| $_GAU2 | `tu-124!rsbn_dme` | 1641,1281 31x31 | — |  |
| $_GAU3 | `STT_ARK11_V1_4!ARK11_1_Pult` | 11,395 294x307 | C .gau, 8 layers |  |
| $_GAU3 | `STT_ARK11_V1_4!ARK11_2_Pult` | 10,711 294x307 | C .gau, 8 layers |  |
| $_GAU3 | `STT_IL18_V2_1!NAV1_Pult` | 315,851 148x171 | C .gau, 4 layers |  |
| $_GAU3 | `STT_IL18_V2_1!NAV2_Pult` | 318,672 148x171 | C .gau, 4 layers |  |
| $_GAU3 | `STT_IL18_V2_1!KURS_MP_OBI_1` | 374,487 172x175 | C .gau, 6 layers |  |
| $_GAU3 | `STT_IL18_V2_1!KURS_MP_OBI_2` | 553,486 172x175 | C .gau, 6 layers |  |
| $_GAU3 | `IL18!Fuel_panel` | 475,667 538x348 | C .gau, 29 layers |  |
| $_GAU3 | `groza_154_4_01!ICU` | 733,375 280x287 | C .gau, 12 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_ANTIICE_ENG` | 461,364 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_ANTIICE_KR` | 412,364 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_KS_6` | 187,351 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_KURS_MP` | 56,287 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!GauSound_key` | 327,287 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_GearInd` | 327,351 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_RV` | 149,351 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_Autopilot` | 225,351 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AutotrimKey` | 262,351 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AZS_Astro` | 111,351 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!Antiice_Kr_Lamp` | 411,342 15x15 | C .gau, 2 layers |  |
| $_GAU3 | `STT_IL18_V2_1!Antiice_Eng_Lamp` | 460,341 15x15 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!AZS_Tank12_automatic` | 227,287 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `IL18!AZS_Group_II_automatic` | 132,287 12x25 | C .gau, 3 layers |  |
| $_GAU3 | `IL18!PT125` | 20,139 62x107 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PT1000` | 82,157 131x63 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PO1500` | 439,270 12x25 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PT125_Lamp` | 428,178 16x16 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PT500_Lamp` | 321,178 16x16 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PT500` | 242,139 61x107 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PT125_Lamp` | 427,178 16x16 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!PT500_Lamp` | 320,178 16x16 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!COM_1` | 529,379 200x92 | — |  |
| $_GAU3 | `STT_IL18_V2_1!COM_2` | 529,277 200x93 | C .gau, 8 layers |  |
| $_GAU3 | `STT_IL18_V2_1!Transponder` | 508,166 230x107 | C .gau, 6 layers |  |
| $_GAU3 | `IL-38!IV-50P` | 319,597 12x61 | — |  |
| $_GAU3 | `STT_IL18_V2_1!RV_WarnKey` | 441,395 77x78 | C .gau, 4 layers |  |
| $_GAU3 | `STT_IL18_V2_1!AutotrimInd` | 329,352 95x121 | C .gau, 4 layers |  |
| $_GAU3 | `STT_IL18_V2_1!IKU_1` | 741,162 182x202 | C .gau, 9 layers |  |
| $_GAU3 | `STT_RV5m_UVID!UVID_F` | 314,-20 173x184 | C .gau, 12 layers |  |
| $_GAU3 | `IL18!Tank12_fuelmeter` | 880,28 131x131 | C .gau, 4 layers |  |
| $_GAU3 | `IL18!Tank12_perecryv` | 927,272 63x97 | C .gau, 2 layers |  |
| $_GAU3 | `IL18!Tank12_Nasosy_Perekachki` | 931,177 83x96 | C .gau, 4 layers |  |
| $_GAU3 | `IL18!Tank12_perecryv_Lamp` | 1008,300 16x16 | C .gau, 2 layers |  |
| $_GAU3 | `STT_IL18_V2_1!DME_1_2_Key` | 321,558 38x21 | C .gau, 3 layers |  |
| $_GAU3 | `STT_IL18_V2_1!COM_1` | 529,379 200x92 | C .gau, 8 layers |  |
| $_GAU3 | `76!var_75` | 527,12 148x148 | XML, 2 layers |  |
| $_GAU3 | `tu-124!rsbn_sw` | 55,350 12x25 | — |  |
