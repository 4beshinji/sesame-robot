# 車輪制御基板のファームウェア (実機未試験)

[Sesame Wheel Board](../../hardware/pcb/wheel-board/README.md) (ESP32-S3) 用。N20車輪4輪の速度制御、
オドメトリ、保護を受け持ち、HOST UARTかUSBからテキストの命令で動く。WiFiは使わない。

| ファイル | 内容 |
|---|---|
| `wheel-board-firmware.ino` | ピン、PWM、エンコーダ、IMU、INA226、通信 |
| `wheel-control.h` | 命令、速度制御、オドメトリ、保護 (Arduinoに依存しない) |
| `test/test_control.cpp` | `wheel-control.h` のPC上の試験 (モータ模型) |
| `test/test_link.cpp` | 本体側の `../wheel-link.h` と `wheel-control.h` をつないだ試験 |

## 書き込み

Arduino IDEで `wheel-board-firmware.ino` を開く。追加ライブラリは不要。

- ESP32コア (Espressif) 3.x以降。3.3.13と4.0.0でコンパイルを確認した
- Board `ESP32S3 Dev Module`、USB CDC On Boot `Enabled`、Flash Size `16MB`、PSRAM `Disabled`
- 書き込めないときは、BOOTを押したままRESETを押して離す

## 最初の動作確認

車輪を床から浮かせ、電池 (または電流制限付き電源) をつないで、シリアルモニタ (115200、改行あり) で行う。

1. `s`: 電圧が正しいか。USBだけだと約0 Vで、モータ命令は `err novm` になる。
2. `test`: FL、FR、RL、RRの順に0.6秒ずつ回る。
   - 後ろ向きに回った車輪は `cfg mfl 1` のように反転する (`mfl` `mfr` `mrl` `mrr`。1なら0に)。
     初期値は右側だけ1。
   - `encoder reversed` と出た車輪は `efl` `efr` `erl` `err` を反転する。
   - `no counts` はエンコーダの配線を確認する。
3. `enc` の値を見てから車輪を手で10回転させ、もう一度 `enc`。差の1/10を `cfg cpr 値` に入れる
   (初期値2800は7 PPR、ギヤ比1:100の仮定)。
4. `cfg dia 値` に車輪の実測直径 (mm) を入れ、`cfg save`。
5. `v 100 0 2000` で2秒前進し、`s` の速度が約100になるか見る。

## 命令

1行1命令。返事は `ok ...` か `err 理由`。単位はmm/s、mrad/s、ms。回転は左が正。

| 命令 | 動作 |
|---|---|
| `v 速度 旋回 [時間]` | 走行姿勢 (腰90/90/90/90) で走る |
| `t 旋回 [時間]` | 旋回姿勢 (STAND) でその場旋回する |
| `w FL FR RL RR [時間]` | 車輪ごとの速度 |
| `b` / `h` | ブレーキ / 位置保持 (歩行中に使う) |
| `c` | モータの電源を切る。エラーもこれで解除する |
| `s` / `stream 周期` | 状態を1回 / 周期的に返す (0で停止) |
| `z` | オドメトリを0にする |
| `enc` / `test` | エンコーダの累計 / 車輪の試験 |
| `cfg` / `cfg 名前 値` / `cfg save` / `cfg reset` | 設定。変更は `c` の状態でだけできる |

- **`v` `t` `w` は300 msで切れて減速停止する。** 走り続けるには100 ms程度の間隔で送り直す。
  `時間` で最大5000まで延ばせる。
- `v` と `t` は脚の姿勢を変えない。先にサーボ側で姿勢を作る。
- 行末に `*XX` (それより前の全文字のXOR、16進2桁) を付けると検査する。例: `v 1 0*77`
- 起動時と `c` の後はモータが切れていて、車輪は空転する。

状態の行:

```
S mode error 電圧mV 電流mA 速度FL FR RL RR 向きmrad 旋回mrad/s 傾き度 x y
S drive none 7412 830 100 99 101 100 12 -3 2 1520 -8
```

電流はロボット全体の値。INA226がなければ電圧は-1、IMUがないか校正前なら傾きは-1。

## 保護

次のときはモータを切り、`! 理由` を両方のポートへ送る。`c` で解除するまで動かない。

| 理由 | 条件 |
|---|---|
| `novm` | 電池電圧が5 V未満 |
| `lowbat` | 6.2 V未満が5秒続いた |
| `driver` | DRV8833がnFAULTを出した (過電流、過熱) |
| `stall` | 強く押しても0.7秒回らない (ロック、エンコーダの断線や逆接続) |
| `tilt` | 60度を超えて傾いた (`cfg tilt` で変更、0で無効) |

- モータの平均電圧は6 Vまで (`cfg volt`)。電池電圧に合わせてPWMを絞る。
- プログラムが1秒止まるとウォッチドッグで再起動し、モータは切れる。
- 電池の監視はモータの通電中だけ。`c` の状態では過放電を防がないので、電源を切ること。

LED: 点灯は通電中、2秒ごとの短い点滅は待機、速い点滅はエラー。

## サーボ側からの使い方

`sesame-firmware-main.ino` で `WHEEL_BOARD` を `true` にする。配線、命令、画面の操作は
[本体ファームウェアのREADME](../README.md#wheels-wheel-sesame) を見る。通信は `../wheel-link.h` にある。

本体のシリアルモニタからは `wh 命令` でこの基板に直接送れる (例: `wh test`、`wh cfg dia 31.5`)。

## PC上の試験

```sh
cd firmware/wheel-board-firmware
g++ -std=c++17 -Wall -Wextra -fsanitize=address,undefined -o /tmp/t test/test_control.cpp && /tmp/t
g++ -std=c++17 -Wall -Wextra -fsanitize=address,undefined -o /tmp/t test/test_link.cpp && /tmp/t
```

速度制御の係数 (`kff` `kp` `ki` `kw` `khold`) はモータ模型で決めた初期値で、実機での調整が要る。
