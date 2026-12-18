# 12班 Duel 沼田智也の戦略B

相手の次の進入候補を避け、体力と体長差で餌取りを切り替えるDuel用の蛇です。

## 戦略

1. 壁と双方の胴体への衝突を避ける。
2. 相手が自分以上の長さの場合、相手の頭が次に入れるマスを避ける。
3. 自分が1歩動いた後の盤面で、BFSにより空き領域と餌までの距離を調べる。
4. 餌を食べたときは、成長した胴体で空き領域と出口を確認する。
5. 体力が餌までの距離＋12以下、または相手以下の体長なら餌を優先する。
6. それ以外は、広さと次の移動の選択肢を優先する。

上下左右の候補を比較して毎ターン判断します。

## 動かし方

Python 3.13で動作確認しています。

    python -m pip install -r requirements.txt
    python main.py

サーバーは標準でポート8000に起動します。ポートは環境変数 PORT で変更できます。

Battlesnake CLIで11×11のStandardの対戦に参加させてください。

    battlesnake play -W 11 -H 11 -g standard -t 500 --name numata --url http://localhost:8000 --name opponent --url http://localhost:8001 --browser

http://localhost:8001 は対戦相手のURLへ置き換えてください。

## 検証

12月18日に feature/duel-yuya のコミット b86855b と500ms設定で配置を入れ替えて2戦し、1勝1敗でした。APIエラーとタイムアウトはありませんでした。
