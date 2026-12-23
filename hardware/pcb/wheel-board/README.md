# Sesame Wheel Board v1 (設計済み、未製作、未試験)

[Wheel-Sesame](../../variants/wheel-sesame/README.md) の車輪側を1枚にまとめた基板。S2 Mini #2、
DRV8833モジュール x2、IMU、INA226モジュール、VM用コンデンサを置き換える。サーボとOLEDは従来どおり
S2 Mini #1 (または Distro V3.2) が受け持ち、UARTでつなぐ。

<img src="assets/top.png" alt="top" width="49%"> <img src="assets/bottom.png" alt="bottom" width="49%">

74.4 x 31.8 mm、4層 (信号 / GND / 3V3とVM / 信号)、部品は表面だけ。コネクタと電源線は裏面。

## 回路

| 部分 | 内容 |
|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8、USB-C直結 (USB Serial/JTAG)、BOOTとRESETボタン、LED |
| 電源入力 | 2S LiPo (6.0-8.4 V)。P-FETで逆接保護、5 mΩシャント、INA226 (0x40) |
| UBEC出力 | `UBEC+/-` は逆接保護とシャントの後。INA226はロボット全体の電流を測る |
| 3.3 V | SY8120降圧。電池とUSBのダイオードOR。USBだけのときはモータに給電しない |
| モータ | DRV8833PWP x2、VM直結、検出抵抗0.2 Ωで1輪あたり約1 Aに制限 |
| IMU | ICM-42688-P (I2C 0x68、割り込みあり) |

INA226の校正はシャント5 mΩで行う (測定範囲は約±16 A)。過電流保護はないので、**電池の直近に
ヒューズを必ず入れる**。N20は6 V品なので、PWM上限を `6.0 / Vbat` に制限する。

### GPIO

| 機能 | GPIO |
|---|---|
| 車輪PWM IN1/IN2 | FL 9/10、RL 11/12、FR 13/14、RR 21/47 |
| エンコーダ A/B | FL 15/16、RL 17/18、FR 40/41、RR 38/39 |
| I2C SDA/SCL | 48 / 42 |
| nSLEEP (10 kΩでGND) / nFAULT (10 kΩで3V3) | 8 / 7 |
| IMU INT1 | 6 |
| UART TX / RX | 4 / 5 |
| LED | 2 |

### コネクタ (裏面)

- 車輪 x4: JST PH 2.0 mm 6ピン。1 M1、2 GND、3 A、4 B、5 3V3、6 M2。汎用N20 (Chihai) と同じ順。
  **ケーブルの線順は品によって違うので、挿す前にGNDと3V3をテスターで確認する。**
- HOST: JST PH 3ピン。1 GND、2 RX (相手のRXへ)、3 TX (相手のTXへ)。
- `BAT+/-`、`UBEC+/-`: 線を直接はんだ付け。

## ファームウェア

[`firmware/wheel-board-firmware/`](../../../firmware/wheel-board-firmware/README.md)。書き込み、車輪の試験、命令はそちらを見る。

## 発注 (JLCPCB)

`fab/` の3ファイルを使う。4層、1.6 mm、1 oz、組立は表面 (Top) のみ。最小の配線幅0.15 mm、
間隔0.135 mm、ビア0.5/0.3 mm。

| ファイル | 用途 |
|---|---|
| `Gerber_sesame-wheel-board.zip` | 基板 |
| `BOM_JLCPCB_sesame-wheel-board.csv` | 部品表 (28行、51個) |
| `PickAndPlace_sesame-wheel-board.csv` | 実装座標 |
| `Schematic_sesame-wheel-board.pdf` | 回路図 |

手ではんだ付けする部品: JST `B6B-PH-K-S` x4 (C131342)、`B3B-PH-K-S` x1 (C131339)、電源線4本。

**発注前に確認すること**

1. 在庫と価格。部品番号は調べたが、現在の在庫は確認していない。
2. 組立プレビューで全ICの1番ピンの向き。U1、U5、Q1、J10はV3.2基板のデータと照合済み。
   **U2、U3、U4、U6、U7、D1、D2、C17、C18は未照合。**
3. 最初は最少枚数にする。試作していない初版なので、回路の誤りが残っている可能性がある。

## 最初の通電

1. 電池をつながず、USBだけで3V3を測る。
2. 電流制限付き電源 (7.4 V、0.3 A) を `BAT` につなぎ、VM、3V3、発熱を確認する。
3. 1輪だけつないで回し、失速時の電流制限とDRV8833、VM周辺の温度を見る。
4. 残りの車輪、UBEC、サーボ側の順につなぐ。

## 検査結果

- 232ピンすべてで、設計データ、回路図、基板のネットが一致。未接続0、ベタの孤島による分断0。ERCエラー0。
- DRCのエラーは8件で、すべて前側のねじ穴H1、H2がESP32のアンテナ禁止領域に入ることによる。
  WiFiは使わない前提で許容した。**この基板のWiFi/BLEは感度が落ちる。**
- 筐体との干渉なし (部品は外形寸法の直方体で確認)。
- 未確認: 実機動作、発熱、ノイズ、降圧回路の安定性、JLCPCB側の製造チェック。各DRV8833のVMピンへの
  給電はビア1個なので、2輪同時の失速を続けない。

## 作り直し

部品、ネット、配置は `scripts/design.py` だけに書いてある。`hardware/pcb` で実行する。

```sh
wheel-board/scripts/build.sh   # 配置、自動配線 (router.cpp)、ベタ、DRC。約40秒
wheel-board/scripts/fab.sh     # 回路図、ERC、ネット照合、製造ファイル
```

`build.sh` は配線をすべて引き直すので、KiCadで手直しした `.kicad_pcb` は上書きされる。
