# Text_Extraction_PDF

横書きPDFから文字を抽出し、UTF-8のテキストとして出力するPython製CLIです。ページごとに一段組と二段組を判定します。処理はローカルで完結します。

## Windowsで使う

Python 3.14で動作確認しています。PowerShellでこのフォルダーに移動し、初回に次のコマンドを実行します。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

付属のPDFを読み取り、結果を画面に表示します。

```powershell
.\.venv\Scripts\python.exe extract.py "test\二段組.pdf"
```

ファイルに保存するには `-o` で新しいファイル名を指定します。既存ファイルは上書きしません。

```powershell
.\.venv\Scripts\python.exe extract.py "test\二段組.pdf" -o "結果.txt"
```

## 読み順を調整する

| オプション | 動作 |
| --- | --- |
| `--columns auto`（既定） | 中央付近の単語の少ない位置を探し、両側の文字量から段組を判定 |
| `--columns 1` | ページ全幅を上から行ごとに抽出 |
| `--columns 2` | 中央で二分し、左段の全文に続けて右段を抽出 |

段とページの間には空行を入れます。全幅の表や見出しが混在すると読み順が崩れる場合があります。二段固定ではその見出しも左右に分割されます。縦書き、左右の幅が異なる段組、表では読み順が崩れる場合があります。

OCRには対応していません。画像だけのページは空欄になり、全ページで文字が取得できない場合はエラーになります。パスワード入力が必要なPDFは対象外です。

終了コードは成功時に0、読み書きの失敗時に1、引数の誤りで2です。

## テスト

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s test -v
```

## 論文の数式・画像・参考文献

`--assets` に新規フォルダーを指定すると、抽出した素材を保存します。本文も必要な場合は `-o` を併用してください。

```powershell
.\.venv\Scripts\python.exe extract.py paper.pdf --assets result -o paper.txt
```

| 保存先 | 内容 |
| --- | --- |
| equations/ | 中央付近に独立して配置された数式のPNG。隣接した複数行の式はまとめて保存 |
| images/ | 埋め込み画像の表示領域を216 dpiで描画したPNG |
| figures/ | Figure 1: などの図番号の上側を切り出したPNG。線や文字で構成された図も対象 |
| references.txt | References、Bibliography、参考文献の見出し以降にある [1] や 1. 形式の文献を1件1行で保存 |
| manifest.json | 各項目のページ番号、画像の相対パスと座標、数式の抽出文字、図説明の先頭行、文献一覧 |

座標は左上を基準にポイント単位で記録します。画像のある種類だけフォルダーが作られます。図と埋め込み画像には重複があります。数式の文字列は検索用で、分数や添字の配置はPNGで確認してください。LaTeX変換、本文中の数式には対応していません。レイアウトによっては見出しの混入や抽出漏れがあります。二段組の文献一覧は `--columns 2` で左右に分けて処理できます。数式と図は段ごとに検出し、図説明が段をまたぐ場合は全幅を使います。番号のない文献はぶら下げインデントから区切りを推定し、出力順に番号を付けます。

### arXivでの検証

Vaswani et al., [Attention Is All You Need](https://arxiv.org/abs/1706.03762) の15ページ版で確認しました。図1〜5、埋め込み画像3点、数式5ブロック（式1〜3と番号なし2組）、文献1〜40を抽出しました。図3には節見出しも含まれます。

以下の手順で検証用PDFを用意すると、通常のテスト実行時に論文の統合テストも実行します。PDFと抽出物はGitの管理対象外です。

```powershell
New-Item -ItemType Directory -Force verification
foreach ($id in '1512.03385','1706.03762','1810.04805') {
    Invoke-WebRequest "https://arxiv.org/pdf/$id" -OutFile "verification/$id.pdf"
    Start-Sleep -Seconds 3
}
.\.venv\Scripts\python.exe -m unittest discover -s test -v
```

二段組でも次の2件を確認しました。文献数は抽出した項目数です。本文のハイフネーションや数式の記号、各文献の文字列全体の完全性は保証しません。

| 検証用PDF | 図 | 独立数式の抽出ブロック | 文献 |
| --- | --- | --- | --- |
| [ResNet](https://arxiv.org/abs/1512.03385) | 7 | 2 | 50（番号付き） |
| [BERT](https://arxiv.org/abs/1810.04805) | 5 | 0 | 56（字下げから推定） |

## GitHub Actions

push、プルリクエスト、手動実行でRuffの静的解析・整形確認、セキュリティ規則（S）、pip-auditによる直接・間接依存の監査、unittestを実行します。通常のCIでは外部PDFが必要な3件はスキップします。Actionsの「Python checks」を手動実行すると、arXivから3件を取得し、test/papers.sha256と一致する場合に統合テストも実行します。論文の改版時は差分を確認してからハッシュと期待値を更新してください。

## LaTeXの原式を保存する

論文PDFに対応するarXiv IDを指定すると、arXivからTeXソースを取得して独立数式を保存します。外部に送るのはIDで、PDFはアップロードしません。版を固定するには末尾に `v1` などを付けます。

```powershell
.\.venv\Scripts\python.exe extract.py paper.pdf --assets result --arxiv 1706.03762
```

手元にソースがあれば、ネットワーク接続なしでも実行できます。

```powershell
.\.venv\Scripts\python.exe extract.py paper.pdf --assets local-result --tex-source source.tar.gz
```

- UTF-8の単一 .tex または .tar.gz を指定します。分割原稿ではアーカイブ内の `\input{...}` と `\include{...}` をたどります。入力と展開後のサイズ上限は各32 MiBです。
- `equations.tex` に独立数式を、`manifest.json` の `latex` に各原式と出典ファイル名を保存します。Transformerで5ブロック、ResNetで2ブロックを確認しました。
- 原式取得と数式OCRは独立数式が対象です。PDFとソースの版や内容の一致は検証しません。PNGと原式は別々に記録します。
- 出力は原稿の断片です。独自マクロやパッケージ定義が必要な場合があります。コメントや条件分岐などのTeX構文を完全には解釈しません。取得したTeXは自動コンパイルしません。

## PDFの独立数式をOCRでLaTeX化する

TeXソースがないときに使えるオプションです。Python 3.12で検証しました。通常の本文抽出にOCR環境は不要です。

```powershell
py -3.12 -m venv .venv-ocr
.\.venv-ocr\Scripts\python.exe -m pip install -r requirements-ocr.txt
.\.venv-ocr\Scripts\python.exe extract.py paper.pdf --assets result --math-ocr
```

CUDA 12.8版を使った検証では、requirements-ocr.txtの導入前に次を実行する構成を使いました。

```powershell
.\.venv-ocr\Scripts\python.exe -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu128
```

- pix2texを選択すると初回にpix2texの学習済みモデル2件（約122 MB）を公式GitHubから取得し、SHA-256を照合して .ocr-models に保存します。認識はローカルで実行します。
- `--ocr-device auto` はCUDAが使える場合にGPUを選びます。`cpu` と `cuda` も指定できます。
- `--arxiv` または `--tex-source` を併用するとソースを優先します。原式の取得に失敗した場合に文書単位でOCRに切り替えます。原式の一部だけを補完する機能はありません。
- 文字の位置から検出した独立数式のPNGが対象です。画像のみのスキャンPDFからの位置検出、本文中の数式は対象外です。対象が0件なら equations.tex は作成されません。
- equations.tex と manifest.json の latex に保存します。OCR項目にはページ、画像パス、デバイス、推論秒数、review_required が入ります。missing_numbers はPDFの抽出文字中にあった3桁以上の数字列がOCR結果にない場合の候補です。指数が連結される場合もあり、空でも正解とは限りません。原画像と照合してから使ってください。

### 精度を比較する

同じ版の論文で、原式とOCRのブロックが同じ順番に並ぶことを目視確認してから実行します。

```powershell
python compare_ocr.py source-result/manifest.json ocr-result/manifest.json
```

Transformerの5件とResNetの2件で試したところ、CPU、GPUともに7件中1件が正規化後に完全一致しました。空白、数式環境、一部の演算子や添字の表記を整理し、文字列を比較しています。数学的な同値性は判定しません。独自マクロの違いでも不一致になります。実際に10000を1000と認識した例があります。

## PP-FormulaNet_plus-L と pix2tex の切り替え

`--math-ocr` の既定は従来どおり pix2tex です。PaddleOCR版はPython 3.12の別環境で検証しました。次の手順ではCPU版を導入します。

```powershell
py -3.12 -m venv .venv-paddle
.\.venv-paddle\Scripts\python.exe -m pip install -r requirements-paddle.txt
.\.venv-paddle\Scripts\python.exe extract.py paper.pdf --assets paddle-result --math-ocr --ocr-engine paddle --ocr-device cpu
```

初回にPaddleOCRがモデルを取得します。あらかじめ[公式モデル](https://huggingface.co/PaddlePaddle/PP-FormulaNet_plus-L/tree/main)を配置する場合は、リポジトリ内の `.ocr-models/PP-FormulaNet_plus-L/` に inference.yml、inference.json、inference.pdiparams、config.json を保存してください。GPU利用には別途GPU版PaddlePaddleが必要です。原式を優先する挙動は両モデルで共通です。

### 同じ論文でのCPU比較

元画像7件はバイト単位で一致することを確認しました。どちらも孤立した式番号を除去し、pix2texだけに従来の70%縮小を適用しました。前回のpix2texのCPU出力を再利用しています。各モデルはCPU 4スレッド設定です。

| 数式 | pix2tex 類似度 | PP-FormulaNet_plus-L 類似度 |
| --- | ---: | ---: |
| Transformer / Attention | 90.0% | 92.6% |
| Transformer / MultiHead | 68.8% | 73.8% |
| Transformer / FFN | 100.0% | 100.0% |
| Transformer / 位置エンコーディング | 78.0% | 91.1% |
| Transformer / 学習率 | 72.8% | 86.5% |
| ResNet / 式1 | 71.4% | 66.7% |
| ResNet / 式2 | 73.3% | 60.0% |
| 7件の単純平均 | 79.2% | 81.5% |
| 正規化後の完全一致 | 1/7 | 1/7 |
| 認識呼び出しの合計（モデル読み込みを除く） | 5.30秒 | 72.24秒 |

比較には compare_ocr.py を使います。両モデルに同じ正規化を適用し、aligned 環境や位置合わせ記号も除去しました。類似度は1から文字単位の編集距離を長い方の文字数で割った値を引いたものです。正答率ではありません。Paddle版は位置エンコーディングの10000と学習率のmodelを正しく読み取りました。ResNetでは原式の独自マクロと太字や括弧の書式の違いがスコアを下げています。少数例での測定なので、他の論文でも同じ順位になるとは限りません。
