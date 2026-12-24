# Wheel-Sesame: 足先4輪バリアント (設計案、未製作、全筐体のCADあり)

原型の8サーボ脚に、足先ごとの独立駆動輪、エンコーダ、IMU、電源監視を足す。
価格と在庫は未確認。寸法は `hardware/cad/Sesame-ESP32-v122.step` の実測値。

## 構成

車輪側の電装は、専用基板 [Sesame Wheel Board](../../pcb/wheel-board/README.md) (ESP32-S3) か、
市販モジュールの組み合わせで作る。どちらも未製作。以下の図と「発注リスト」「配線」はモジュール版で、
専用基板を使う場合の違いは次の表のとおり。

| 項目 | 専用基板を使う場合 |
|---|---|
| 不要になる部品 | S2 Mini #2、DRV8833、IMU、INA226の各モジュール、VM用コンデンサ、JST-GH |
| 追加で要る部品 | JST PH 2.0 mmのケーブル (6ピン x4、3ピン x1) |
| 台座 | `Wheel-Deck` の代わりに `Wheel-Board-Carrier` |
| 電源の順 | 電池、ヒューズ、SW、基板のBAT、基板のUBEC出力、UBEC |
| GPIOとピン順 | 基板のREADMEに従う (下の「配線」の表は使わない) |
| ファームウェア | [`firmware/wheel-board-firmware/`](../../../firmware/wheel-board-firmware/README.md)。本体側は [`WHEEL_BOARD` を `true`](../../../firmware/README.md#wheels-wheel-sesame) にする |

```
2S LiPo ─ ヒューズ ─ SW ─ INA226 ─┬─ 5V 6A buck ─ MG90S x8、S2 Mini x2 (5V)
                                  └─ DRV8833 x2 (VM 直結) ─ N20 x4

S2 Mini #1 (既存ファーム、WHEEL_BOARD true): サーボ x8、OLED、WiFi
    │ UART 3.3V
S2 Mini #2 (新規ファーム): 車輪PWM x8、エンコーダ x4、IMU、INA226
```

| 判断 | 理由 |
|---|---|
| MCUを2つに分ける | ESP32-S2のLEDCは8chで、既存サーボ8本が使い切る。MCPWMもないので、1個のS2では車輪8入力をLEDCで駆動できない |
| #2もS2 Mini | LEDC 8ch = DRV8833の8入力、PCNT 4ユニット = エンコーダ4個。PCA9685は不要 |
| #1は後で交換可能 | フォーク版V3.2基板にするなら、U6ヘッダのIO47/IO48をUARTに使う |
| 6V DC-DCを省く | DRV8833のVMは2.7-10.8Vで、2S満充電8.4Vを直結できる。INA226の電圧からPWM上限を `6.0 / Vbat` に制限する |

## 車輪の向き

**車軸は脚の放射方向 (膝の軸と直交する水平方向)、車輪は足の真下、モータは外側に出す。**

| 姿勢 | 腰サーボ (R1/R2/L1/L2) | 結果 |
|---|---|---|
| 走行 | 90/90/90/90 | 4輪が前後を向く。ホイールベース 62.8 mm、トレッド 124.4 mm |
| その場旋回 | 135/45/45/135 (既存のSTAND) | 4輪が接線方向を向く |

膝はどちらもSTANDの値 (R3 180、R4 0、L3 0、L4 180)。

- 車軸を膝軸と平行にすると、直進時に脚を前後へ向けることになり、足のトレッドは約36 mmまで
  狭まる。腰サーボも可動端 (0/180度) に張り付くので採用しない。
- モータを内側に向けると、歩行で脚を約40度上げたときにモータ端が床に当たる。外側に出せば、
  足先ユニットは床から19 mm浮く。
- 歩行の蹴り方向は車輪の転がる方向と同じ。歩行中はDRV8833をブレーキ (IN1=IN2=1) にするか、
  エンコーダで位置保持する。空転させると歩けない。

## 足先ユニット (未印刷、未試験)

<img src="../../printing/assets/wheel-foot-preview.png" alt="wheel-foot-preview" width="80%">

標準の足 (R3/R4/L3/L4) と交換する。サーボ取付部は標準品と同じ形状で、4脚とも同じ部品。

| ファイル (`hardware/printing/stl/wheel-foot/`) | 数 | 印刷 |
|---|---|---|
| `Wheel-Foot-x4.stl` | 4 | 出力時の向き (横倒し)、PETG、壁4周、上部の足板の下だけサポート |
| `Wheel-Foot-Cap-x4.stl` | 4 | 平置き |

- 組立: モータを下から入れ、ふたをM2タッピング4本で締める (1脚あたり。M2x5可、M2x6推奨)。
  抜け止めが要る場合は前板の穴からM1.6x3を2本。
- 車軸は膝軸の41 mm下。接地点は標準の足先より10 mm下がる。車輪は外径34 mmまで。
- 歩行の範囲では当たらないが、**脚をほぼ真上 (膝150度超、腰が前後寄りのとき) まで上げると、
  モータが上カバーに当たるおそれがある**。L3/R4を180、R3/L4を0にするポーズ (waveなど) は
  車輪化後に制限する。本体ファームウェアは `WHEEL_BOARD true` で膝を150度までに抑える。
- 寸法は `hardware/cad/tools/wheel_foot.py` の先頭の定数。変更後は
  `bash hardware/cad/tools/run.sh hardware/cad/tools/wheel_foot.py` で再生成と干渉確認ができる。

### モータの寸法

| 項目 | 値 (mm) | 出典 |
|---|---|---|
| ギヤ部 | 10 x 12 x 9 | Pololu図面、Handsontec図面 (一致) |
| モータ缶 | 15 | 同上 |
| 出力軸 | φ3、Dカット2.5、長さ10 | 同上 |
| ボス | φ4 (高さ0.7はPololuのみ) | 同上 |
| 取付穴 | 2-M1.6、ピッチ9 | Pololu (ピッチはHandsontecも一致) |
| 全長 (エンコーダ込み、軸除く) | 32.5以下 | Pololu |
| エンコーダ基板の幅 | 13.6 / 18.5 | Pololu / Adafruit汎用品 |

エンコーダ基板はモータ受けの外にあるので、形が違っても足には当たらない。汎用品 (Chihai) は
3.3V対応で、ピン順は M1、GND、C1、C2、VCC、M2。**本書のJST順と違うので配線時に並べ替える。**

- [Pololu図面](https://www.pololu.com/file/0J949/micro-metal-gearmotors-dimensions.pdf)、
  [Pololu STEP (60 MB)](https://www.pololu.com/file/0J2042/Pololu%20Micro%20Metal%20Gearmotor%203D%20(STEP)%20Models.zip)
- [Handsontec GA12-N20](https://www.handsontec.com/dataspecs/GA12-N20.pdf)、
  [Adafruit 4641 (Chihai) 仕様書](https://cdn-shop.adafruit.com/product-files/4641/n20+motors_C15011+6V.pdf)

## 発注リスト

| 部品 | 数 | 検索語 | 選ぶ条件 |
|---|---|---|---|
| MG90S | 10 | `MG90S 180 metal gear servo` | 180度品 (360度品は不可)、予備2 |
| LOLIN S2 Mini | 3 | `LOLIN S2 Mini ESP32-S2FN4R2` | 予備1 |
| SSD1306 OLED | 1 | `0.96 SSD1306 I2C 4pin` | 128x64、I2C |
| N20 エンコーダ付 | 5 | `N20 encoder gear motor 6V 150RPM` | 失速電流1 A以下、3 mm D軸、A/B相、エンコーダが3.3V動作、予備1 |
| 車輪 | 4 | `N20 rubber wheel 32mm 3mm D shaft` | 外径32 mm、幅8 mm以下 |
| DRV8833モジュール | 3 | `DRV8833 module` | 18.5 x 18 mm以下。裏に放熱パッドのある品 (PWPは1.5 A RMS、PWは0.5 A)、予備1 |
| IMU | 1 | `ICM42688P module I2C` | 3.3V |
| INA226 | 1 | `INA226 module R010` | **シャントR010 (約8 A)。R100品は約0.8 Aまで** |
| 5V buck | 1 | `5V 6A UBEC 2S` | 47 x 24 x 9 mm以下、連続5 A以上、入力6-8.4Vで5Vを維持 |
| 2S LiPo | 1 | 国内RC店 | 1000 mAh前後、25C以上、**73 x 36 x 18.5 mm以下** |
| **2Sバランス充電器** | 1 | 国内RC店 | 元BOMに欠落 |
| **LiPo低電圧アラーム** | 1 | `LiPo voltage alarm 1-8S` | 元BOMに欠落 |
| **ヒューズ+ホルダ** | 1 | `mini blade fuse holder 7.5A` | 元BOMに欠落。電池の直近に入れる |
| 主電源スイッチ | 1 | `KCD1 rocker switch` | DC 7 A以上に耐えるもの。不足ならMOSFETスイッチ |
| 電解コンデンサ | 3 | `1000uF 16V low ESR` | φ10 x 20 mm以下。サーボ5V x1、VM x2 |
| 100 nF | 10 | `104 ceramic capacitor` | モータ端子とVM |
| JST-GH 6pin | 5組 | `JST GH 1.25 6pin cable` | M+、M-、3V3、GND、A、B。GHは定格1 A/極 |
| XT30 | 3組 | `XT30 connector` | |
| シリコン線 | 各1 | `silicone wire 20AWG / 26AWG / 30AWG` | 電源 / モータ / 信号 |
| ねじ | 各1 | `M2x5 self tapping`、`M2.5x5 machine screw` | 約50本、10本 |
| 基板、ヘッダ、熱収縮 | 一式 | `prototype PCB 5x7cm` | 10 kΩも数本 (nSLEEP用) |

**N20は先に1個だけ買って失速電流と寸法を測る。** 残りはその後に発注する。

## 配線 (S2 Mini #2)

| 機能 | GPIO |
|---|---|
| 車輪PWM (FL、FR、RL、RRのIN1/IN2) | 1-8 |
| エンコーダA/B (同じ順) | 9-14、16、18 |
| I2C SDA/SCL (IMU、INA226) | 33 / 35 |
| UART TX/RX (#1のRX 18 / TX 17へ交差接続) | 17 / 21 |
| nSLEEP (両DRV8833、10 kΩでGNDへ) | 34 |

- エンコーダの電源は3.3V。5Vの信号をGPIOに入れない。
- GNDは全系統で共通。モータの戻り電流を信号GNDに通さない。
- #1からの指令が途絶えたら、#2が車輪を止める。
- USB接続時に、USBの5Vと5V buckを同時に給電しない。

## 筐体 (未印刷、未試験)

<img src="../../printing/assets/wheel-body-preview.png" alt="wheel-body-preview" width="100%">

全体の組立モデルは `hardware/cad/Wheel-Sesame.step` (サーボとねじは省略)。

| 部品 | STL (`hardware/printing/stl/`) | 数 | 種別 | 印刷 |
|---|---|---|---|---|
| 上カバー | `wheel-body/Wheel-Top-Cover.stl` | 1 | 標準品を28 mm延長 | 標準品と同じくサポートあり |
| 基板キャリア | `wheel-body/Wheel-Board-Carrier.stl` | 1 | 新規 (専用基板用) | 出力時の向き、サポートなし |
| 電装デッキ | `wheel-body/Wheel-Deck.stl` | 1 | 新規 (モジュール用、キャリアとどちらか) | 出力時の向き、サポートなし |
| 底カバー+電池スリーブ | `wheel-body/Wheel-Bottom-Cover.stl` | 1 | 標準品に追加 | 後端を下に立てる、ブリム推奨 |
| 電池扉 | `wheel-body/Wheel-Battery-Door.stl` | 1 | 新規 | 平置き |
| 足 / モータのふた | `wheel-foot/Wheel-Foot-x4.stl` / `Wheel-Foot-Cap-x4.stl` | 各4 | 新規 | 上記 |
| 内部フレーム | `Internal-Frame-v121.stl` | 1 | 標準品 | 標準設定 |
| 腰関節 | `R1-v117.stl` `R2-v117.stl` `L1-v117.stl` `L2-v117.stl` | 各1 | 標準品 | 標準設定 |

標準の `R3` `R4` `L3` `L4`、`Bottom-Cover`、`Top-Cover` は印刷しない。

### 何をどこに入れるか

| 場所 | 部品 |
|---|---|
| 腹下のスリーブ | 2S LiPo。後ろの扉から抜き差しする |
| 旧電池室 | 5V UBEC、ヒューズの配線 |
| フレーム上面 | S2 Mini #1 (標準位置)、サーボ用ヘッダ基板。プラグ上端はフレーム上面から20 mm以下 |
| キャリア上面 | 専用基板 (M2x5を4本)。コネクタは下向き、USBは後面 |
| デッキ下面 | S2 Mini #2。部品面を下、USBを後ろへ |
| デッキ上面 | 前からDRV8833 x2、IMU、INA226。横にVM用コンデンサ x2 |

モジュールは寸法の個体差が大きいので、デッキの長穴に結束バンドで留める。後面のUSB開口は
下から#1、#2 (モジュール版)、専用基板の順。

### 組立順

1. 底カバーを標準のねじ2本でフレームに留める。スリーブ底の穴からドライバーを通すので、
   **電池を入れる前**に行う。
2. 部品を載せたデッキを上カバーの下から差し込み、側面からM2x5を4本で留める。
   専用基板のキャリアは、車輪とUARTのケーブルを先に挿してから入れ、側面2本と後面2本で留める。
3. 上カバーを標準どおりフレームの下からねじ4本で留める。
4. 電池を入れ、扉をM2x5 2本で留める。両方のリード線を扉の切り欠きから出し、XT30を機体の外で
   つなぐ。充電時は電池を抜く。

### 確認した範囲

`bash hardware/cad/tools/run.sh hardware/cad/tools/wheel_body.py` で再生成と確認ができる。

- 部品どうし、電装品、デッキと電池の抜き差しに干渉はない。腰は前後から真横まで、膝は0-150度で
  車輪と本体が当たらない (腰の向きによっては180度まで)。
- 車高: 腹下 (スリーブ底) は床から約20 mm。全高は約130 mm。
- 電装品は商品ページの寸法に基づく直方体での確認。配線の取り回し、強度、放熱、重心は未確認。

## 進め方

1. 原型のまま組み、STANDと歩行を確認する。
2. N20、車輪、DRV8833を1輪分だけ机上で動かし、失速電流、エンコーダ、ブレーキを確認する。
3. 足先ユニットを1脚分印刷し、脚上げ40度と腰の全可動域で干渉を確認する。
4. 4輪化し、直進とその場旋回を確認する。
5. IMUと速度の閉ループを足す。

## 出典

- [DRV8833 datasheet](https://www.ti.com/lit/ds/symlink/drv8833.pdf): VM、電流、ブレーキ
- [ESP32-S2 datasheet](https://documentation.espressif.com/esp32-s2_datasheet_en.pdf): LEDC、PCNT
- [ESP-IDF chip comparison](https://docs.espressif.com/projects/esp-idf/en/v5.0/esp32s2/hw-reference/chip-series-comparison.html): MCPWMの有無
- [INA226のシャント](https://done.land/components/power/measuringcurrent/viashunt/ina226/)
- [Pololu 150:1 MP + encoder](https://www.pololu.com/product/5140/specs): 150 rpm、失速0.67 A、10 x 12 x 32 mm、11 g (選定の基準品)
