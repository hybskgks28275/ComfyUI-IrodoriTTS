# ComfyUI-IrodoriTTS

**日本語** | [English](README.en.md)

Irodori-TTS-v5-Small、v4.1-Small、v4-Large、および各モデルの公式量子化版に対応するComfyUIカスタムノードです。
ComfyUI V3 API（`ComfyExtension` / `io.ComfyNode` / `define_schema`）形式で実装しています。

| mode | 入力 |
| --- | --- |
| `text` | 読み上げテキスト |
| `text_caption` | 読み上げテキスト＋キャプション（参照音声不要） |
| `text_reference` | 読み上げテキスト＋参照音声 |
| `text_caption_reference` | 読み上げテキスト＋キャプション＋参照音声 |
| `text_speaker` | 読み上げテキスト＋Speaker Inversion |
| `text_caption_speaker` | 読み上げテキスト＋キャプション＋Speaker Inversion |

日本語の音声を標準48 kHzまたは高速24 kHz・モノラルのComfyUI `AUDIO`として出力します。
参照音声の書き起こしは不要です。学習済みのSpeaker InversionとLoRAの推論時の適用に対応します。学習とモデルを量子化する処理は含みません。

## 表示言語

標準表示は英語です。ComfyUIの設定 → Locale → Languageで「日本語」を選ぶと、ノード名、項目名、説明、タグ・絵文字パネル、参照音声の選択・並べ替え、メモリ解放ボタンと状態表示が日本語になります。その他の言語は英語へフォールバックします。言語変更は表示中の独自パネルにも反映します。

読み上げテキスト、キャプション、モデル名、ファイル名、ワークフローの入力キーは変更しません。Python側のエラー文は英語です。標準HTML音声プレーヤー内部の再生・音量などの操作名はブラウザー側の言語設定に従います。

ノード定義の翻訳は`locales/en/nodeDefs.json`と`locales/ja/nodeDefs.json`、独自UIの言語判定は`web/i18n.js`で管理します。

## インストール

### 必要な環境

- Python 3.10以上で動作するComfyUI
- V3 API（`comfy_api.latest`）の`MultiCombo`・`MultiType`に対応するComfyUI
- Git（git cloneでインストールする場合）
- GPUで生成する場合はCUDA対応のPyTorchとNVIDIA GPU。通常版はCPUでも実行できますが、生成に時間がかかります。
- 量子化版を使用する場合は、後述する量子化方式ごとのGPU要件を満たす環境

v4・v5共通のDACVAEは同梱しています。CUDAではSnake活性化関数に `torch.compile` を使うため、初回生成時にコンパイル時間がかかります。CPUやコンパイルが利用できない環境では通常のPyTorch演算で実行します。

### ComfyUI-Managerでインストール

1. ComfyUIの **Manager** を開き、カスタムノードの一覧で `irodori-tts-nodes` を検索します。
2. **Irodori TTS for ComfyUI**（公開者 `hybskgks28275`）の **Install** を選択します。Managerが依存パッケージもインストールします。
3. インストールが完了したらComfyUIを再起動し、ブラウザーを再読み込みします。

### git cloneでインストール

1. ComfyUI本体（`main.py` があるディレクトリ）から次を実行します。

   ```sh
   git clone https://github.com/hybskgks28275/ComfyUI-IrodoriTTS.git custom_nodes/ComfyUI-IrodoriTTS
   ```

2. ComfyUIが使用するPython環境で依存パッケージをインストールします。通常版・量子化モデル・LoRAの依存関係はすべて `requirements.txt` に含まれます。

   **venvの場合**、ComfyUIの仮想環境を有効にし、ComfyUI本体のディレクトリから実行します。

   ```sh
   python -m pip install -r custom_nodes/ComfyUI-IrodoriTTS/requirements.txt
   ```

   **Windowsポータブル版の場合**、`python_embeded` と `ComfyUI` があるディレクトリから実行します。

   ```powershell
   ./python_embeded/python.exe -m pip install -r ./ComfyUI/custom_nodes/ComfyUI-IrodoriTTS/requirements.txt
   ```

3. ComfyUIを再起動し、ブラウザーを再読み込みします。

## 使用方法

サンプルワークフローは、このリポジトリの`examples/`にあります。使用したいJSONファイルをComfyUIの画面へドラッグ＆ドロップするか、ワークフローを開く機能で読み込んでください。
Irodori TTSのサンプルは通常版`Irodori-TTS-v4.1-Small`を使用し、生成音声を`Irodori TTS Save Audio`で保存・試聴します。
以下の説明では入力キーを使用し、ボタン名は英語表示と日本語表示を併記します。

| ワークフロー | 用途 |
| --- | --- |
| `01_text.json` | テキストのみ |
| `06_text_caption.json` | テキスト＋キャプション（音声不要） |
| `02_text_reference.json` | テキスト＋参照音声（1件／複数件） |
| `03_text_caption_reference.json` | テキスト＋キャプション＋参照音声（1件／複数件） |
| `07_text_speaker.json` | テキスト＋Speaker Inversion（埋め込みファイルを選択） |
| `08_text_caption_speaker.json` | テキスト＋キャプション＋Speaker Inversion（埋め込みファイルを選択） |

### v5の英語タグとv4の絵文字

v5の本文で半角の `[` を入力すると、Irodori-TTS公式の `tags.csv` に収録された17,425件からタグを検索できます。例えば `[whisp` と入力すると候補が絞り込まれます。候補には英語タグと日本語訳が並び、確定すると英語タグだけが本文に入ります。クリック、または ↑ / ↓ で選んで Enter / Tab で確定すると、閉じ括弧まで挿入します。Esc で候補を閉じます。CSVは同梱しているため、オフラインでも検索できます。[Irodori-TTSの検索用CSV](https://github.com/Aratako/Irodori-TTS/blob/2cb61fbec0594815809cb59ed01487b1c7157060/docs/tags.csv)

同じ本文欄で半角の `<` を入力すると、7種類のスコープ付きタグと日本語訳が表示されます。例えば `<wh` から `<whisper>` を選ぶと `<whisper></whisper>` が入り、タグの間に本文を入力できます。`</` で終了タグも補完できます。

Generateノードの `model_name` を選ぶと、本文直下のボタンが切り替わります。通常版と量子化版で操作は共通です。

| 選択したモデル | パレットの使い方 |
| --- | --- |
| v5 Small | **Show tags（タグを表示）** で開くパレットには、**Drama-3-Japaneseの日本語タグを英訳した155件**を収録しています。通常タグ145件に加え、**Adult tags（成人向けタグ）** を展開すると10件を追加表示します。日本語UIでは各タグに日本語の意味を併記し、本文には英語だけを角括弧付きで挿入します。[Drama-3-Japaneseのタグ一覧](https://huggingface.co/Aratako/Drama-3-Japanese/blob/e3762febfc794eaa1d08ee9931215365f92968a8/TAG_LIST.md) |
| v4.1 Small・v4 Large | **Show emojis（絵文字を表示）** で、表示言語のラベルが付いた45種類の絵文字を選べます。 |

例えば、v5で「こんにちは。」の先頭にカーソルを置き、**whisper（囁き）** を選ぶと、本文は `[whisper]こんにちは。` になります。

パレットは初期状態では閉じており、ボタンを押すとノードの右側に開きます。選択範囲があれば置き換え、カーソル位置を指定していなければ末尾に追加します。続けて挿入でき、本文欄で Ctrl+Z を押すと取り消せます。閉じるには本文直下のボタンをもう一度押すか、**Close（閉じる）** または Esc を使います。クラシック表示とNodes 2.0の両方で使用できます。

`04_multi_reference.json`／`05_multi_caption_reference.json`は複数参照音声用の例です。02／03と同じ統一入力を使います。

1. 使用するワークフローを開き、`text`に読み上げる日本語を入力します。
2. キャプションを使うモードでは`caption`に「穏やかに、少し楽しそうに話す」などの話し方を入力します。
3. 参照モードでは下記のローダーで音声ファイルを選択します。
4. `Irodori TTS Save Audio`の保存先・ファイル名・形式を指定して実行します。音声は保存され、同じノード内で試聴できます。

### 参照音声の選択（1件／複数件共通）

音声をComfyUIの入力ディレクトリ内の`irodori_references/`へ配置してください。標準構成では`ComfyUI/input/irodori_references/`です。フォルダーがない場合は作成してください。

**Irodori TTS Load Reference Audios** の`files`を開き、一覧のチェックボックスで1件または複数件を選択します。
Nodes 2.0では **Select reference audio (multiple files allowed)（参照音声を選択・複数可）** を開きます。ファイル名で絞り込み、チェックボックスで選択できます。
サブフォルダー内の音声も一覧に表示されます。ファイルを追加したら **Refresh audio file list（音声ファイル一覧を更新）** を押してください。
選択を外すと参照対象から除外されます。ファイル自体は削除しません。
選択した音声は **Reference order (top to bottom)（参照順序・上から使用）** に番号付きで表示されます。各行の **↑／↓** で並べ替えられます。
上から1番、2番…の順に連結して参照に使用します。変更した順序はワークフローに保存され、再読み込み後も維持されます。
新しく選択した音声は末尾に追加され、選択を外した音声は順序一覧からも除外されます。

ローダー出力を生成ノードの **`reference_audio`** へ接続します。1件／複数件で入力端子を分けません。
標準の`Load Audio`のAUDIO出力も、この同じ端子へ接続できます。
各ファイルを個別にモノラル化・音量正規化・エンコードし、参照潜在表現を指定順に結合します。
異なる長さやサンプルレートを混在できます。公式ランタイムと同じ合計120秒の参照上限を使用します。
選択済みファイルが削除された場合はエラーで通知し、別のファイルに自動置換しません。

ノード検索名は **Irodori TTS Generate** 、カテゴリは`audio/Irodori TTS`です。
`model_name`で`Irodori-TTS-v5-Small`／`Irodori-TTS-v4.1-Small`／`Irodori-TTS-v4-Large`または各量子化版を選択します。
既定のモデルは`Irodori-TTS-v4.1-Small`です。どちらのモデルも6つの生成モードに対応します。
Largeはモデルファイル約13.2 GB、BF16の重みだけで約6.1 GiBを使用します。

**VRAM 8 GB環境でのシステムRAM要件**：量子化なしの `Irodori-TTS-v4-Large` では、Dynamic VRAMがモデルの重みをCPU側に保持するため、システムRAMにも空きが必要です。重みだけでBF16は約6.1 GiB、FP32は約12.3 GiBです。これに加えて、モデル読み込み時の一時領域、ComfyUIの実行領域、CPUで動かすコーデックの分を見込んでください。必要な空きRAMは精度やワークフローで変わり、VRAM 8 GB環境でのシステムRAMの最低容量は未検証です。

BF16対応のCUDA GPUでは、ComfyUI本体でDynamic VRAMを有効にし、Generateノードで `dynamic_vram=true`、`precision=bf16`、`codec_device=cpu` を選択します。コーデックはシステムRAMを使用します。

### 公式量子化モデル

`model_name`で、例えば`Irodori-TTS-v4-Large-Quantized/int8-weight-only`を選択します。
Smallも同様に`Irodori-TTS-v4.1-Small-Quantized/種類`を選べます。
量子化版はCUDA専用で、`precision`の表示値にかかわらずBF16で計算します。
通常版では`precision`で計算精度を指定します。

| 種類 | 特徴 | 必要なGPU |
| --- | --- | --- |
| `int8-weight-only` | INT8重み、BF16計算。公式の汎用推奨版 | BF16対応NVIDIA CUDA |
| `int8-dynamic` | INT8重みと動的INT8活性値 | BF16対応NVIDIA CUDA |
| `int4-weight-only` | INT4重み、BF16計算。最小サイズ | Ampere以降（CC 8.0以上） |
| `float8-weight-only` | FP8重み、BF16活性値 | Ada以降（CC 8.9以上） |
| `float8-dynamic` | FP8重みと動的FP8活性値 | Ada以降（CC 8.9以上） |

量子化方式のGPU要件を満たさない場合やCPUを指定した場合は、モデル取得前に理由を表示します。
量子化版でも6モード・複数参照・順序指定・モデル再利用・任意アンロードを使用できます。
モデルの種類や量子化方式を変えると、保持中のモデルを解放して切り替えます。
量子化方式による生成速度はGPUや実行環境によって異なります。量子化版を使用する場合は、サンプルの`model_name`を使用したい量子化モデルへ変更してください。FP8の実生成は未検証です。

以下は通常版と共通の入力条件です。
`text`と`text_caption`では参照音声を使用しません。`text`と`text_reference`ではcaptionを使用しません。
参照モードで音声未接続、またはキャプションを使うモードでcaptionが空の場合は入力エラーになります。

### Speaker InversionとLoRA

学習済みファイルを、次のように配置してください。選択肢にはサブフォルダーも表示されます。追加したファイルを選ぶにはComfyUIのノード定義を更新するか、ComfyUIを再起動してブラウザーを再読み込みしてください。

```text
ComfyUI/models/irodori_tts/
  speakers/
    MyVoice/checkpoint_final.speaker.safetensors
  loras/
    MyAdapter/
      adapter_config.json
      adapter_model.safetensors
```

Speaker Inversionを使う場合は`mode=text_speaker`または`text_caption_speaker`とし、`speaker_embedding`でファイルを選択します。後者では`caption`も入力します。参照音声の代わりに話者埋め込みを使用するため、`reference_audio`は接続しないでください。`cfg_reference`で話者条件の誘導強度を調整できます。`speaker_uncond_mode`は既定の`mask`と`noise`から選択でき、話者条件のない側のCFG計算方式を指定します。その他のモードでは`speaker_embedding`を使用しません。

量子化モデルとLoRAの併用にはPEFT 0.20系を使用します。更新時は `requirements.txt` を再インストールしてください。

LoRAはすべてのモードで`lora_adapter`から1つ選択でき、Speaker Inversionとの併用も可能です。公式Irodori-TTSで出力したPEFT形式のフォルダーを使用します。`lora_strength`は0～2で指定し、1が学習時のスケール、0ではアダプター全体を適用しません。`none`を選択した場合もベースモデルを使用します。重みの形式は`adapter_model.safetensors`に対応します。

どちらも学習に使用したベースモデルと対応するものを選んでください。Small用をLargeへ適用するなど、構造が異なる組み合わせには対応しません。同じ構造でも異なるベースモデルでの品質は保証されません。

LoRAは重みにマージせずに適用するため、通常版と公式量子化版の両方で使用できます。Dynamic VRAMではLoRAを含む重みを管理します。LoRAの選択・強度・ファイル更新時はモデルを再ロードし、同じ設定では保持したモデルを再利用します。Speaker Inversionは生成ごとに読み込むため、埋め込みの切り替えでベースモデルを再ロードしません。どちらもメモリ解放ボタンと生成後のアンロードに対応します。

### v5 Smallを使う

量子化版は `model_name` で `Irodori-TTS-v5-Small-Quantized/形式` を選びます。選択した形式の重みと共通トークナイザーを取得します。INT8・INT4はAmpere世代以降、FP8はAda世代以降の対応CUDA GPUで使用できます。

Generateの `model_name` で `Irodori-TTS-v5-Small` を選んでください。初回は通常版の重みとトークナイザーを `models/irodori_tts/Irodori-TTS-v5-Small/` に取得します。本文に `[soft breathy giggle]` や `<whisper>こんにちは。</whisper>` と書くと、その箇所の発声を指定できます。本文直下の「タグを表示」で右側のパレットを開けます。タグを選ぶと英語の `[tag]` がカーソル位置に挿入されます。v4では同じボタンが絵文字パレットに切り替わります。

`text_caption` の `caption` で声質、`style_caption` で話し方を指定します。参照音声・話者埋め込みを使うモードではそちらが声質を決めます。話し方は `style_caption` に入力してください。キャプション併用モードでは従来の `caption` 欄も話し方に使用できます。 `cfg_style` は話し方、`cfg_tag` は本文のタグの強さです。

録音の続きを生成するには、`continuation_audio` に直前の音声、`original_text` にその書き起こし、本文に新しく読み上げる部分を入力します。この機能を使う場合は長文分割をオフにしてください。[公式モデルカード](https://huggingface.co/Aratako/Irodori-TTS-v5-Small)

## 主な設定

| 設定 | 初期値／動作 |
| --- | --- |
| `steps` | 40。拡散のステップ数 |
| `seed` | 0。同じ入力・実行環境・seedで再現。右側の生成後動作で固定／ランダムを選択 |
| `cfg_text` | 3.0。読み上げテキストの誘導強度 |
| `cfg_reference` | 5.0。参照音声の誘導強度 |
| `cfg_caption` | 3.0。captionの誘導強度 |
| `seconds` | 0で自動予測。正の値で生成する秒数を指定（v5は最大60秒、v4系は最大30秒） |
| `duration_scale` | 1.0。自動予測の長さを倍率調整。seconds指定時は使われません |
| `device` | autoでCUDAを優先、CUDAがなければCPU |
| `precision` | 通常版は既定の `fp32` に加え、CUDAで `fp16`、対応GPUで `bf16` を選択可能。量子化モデルはBF16固定 |
| `codec_model` | `standard`（既定、48 kHz）または `fast`（24 kHz）。参照音声のエンコーダーは共通です。切り替えるとモデルとコーデックを再ロードします |
| `cuda_graph` (CUDA Graph) | v5通常版のRFサンプリングを高速化します。既定はオフ。NVIDIA GPUで `dynamic_vram` をオフにし、モデルがVRAMに収まる場合に使用してください。CPU、v4、量子化モデル、Dynamic VRAM動作時は通常推論になります。区間ごとにグラフを記録するため、ステップ数が少ない場合は遅くなることがあります。 |
| `predict_only` | オンでモデルを読み込み、音声の長さを予測して「メモリ解放」の下とログに表示します。音声生成と保存はスキップします |
| `codec_device` | cpu。参照音声のエンコード／生成音声のデコードをCPUで行いVRAMを節約 |
| `allow_download` | true。不足したモデルファイルを実行時に取得 |
| `unload_after_generate` | false。モデルを保持して次回の生成に再利用。trueで生成後に解放 |
| `model_name` | Irodori-TTS-v4.1-Small。Small／Largeを選択 |
| `dynamic_vram` | true。ComfyUI本体のDynamic VRAMが有効なCUDA環境では、TTSモデルの重みを必要に応じて転送・退避 |
| `split_rare_tokens` | 既定はオン。v5は辞書の登録語を補正し、モデルを再ロードせずに切り替えます。v4 Smallはまれなトークンを分割し、変更時に再ロードします。Largeには適用しません。 v5の[補正辞書](src/modules/vendor/irodori_v5/v5_token_splits.tsv)は本文だけに適用し、タグやキャプションは対象外です。 |
| `length_check` | false。v4.1-Smallで `seconds=0` の場合、読み終わりから音声長を推定し、必要なら同じシードで短く再生成します。再生成や再試行がある場合は処理時間が増えます。 |

v4 Largeで `fp16` を選択した場合、数値のオーバーフローを防ぐため、事前学習済みテキストエンコーダーはBF16（非対応GPUではFP32）で動作します。

CUDA Graphは生成区間ごとに作成し、次の生成には持ち越しません。`cudaMallocAsync` を使用した検証ではモデル解放後もPyTorchの割り当てが96 MiB残りました。VRAMに余裕がない場合はオフのまま使用してください。

**音声長の予測**では `seconds=0` で自動予測し、固定秒数なら各区間の指定時間を使います。分割生成では無音時間も加算します。末尾の無音除去や長さチェックで実際の音声は短くなる場合があります。生成するには `predict_only` をオフに戻します。

**高速デコーダー**は初回使用時に専用の `weights.pth` を取得します。波形への変換を高速化するため、出力の帯域は12 kHzまでです。24 kHzでMP3保存する場合は160 kbps以下を指定してください。

生成ノードの数値入力は、クラシック表示の左右矢印、Nodes 2.0の−／＋を押し続けると連続して増減します。
短いクリックは1段階、約0.35秒の長押し後は約0.075秒ごとに1段階変更します。
整数・小数それぞれの刻み幅と上下限を守り、ボタンを離す、矢印から外れる、Escapeを押す、または画面のフォーカスが外れると停止します。
数値の直接入力と中央からのドラッグ操作も使えます。Irodori TTS生成ノードだけに適用し、クラシック表示とNodes 2.0の両方に対応します。

**長文の分割生成**（`long_generation`、既定オフ）を有効にすると、全6モードで原稿を句読点や改行を優先して分割し、順番に生成します。`chunk_max_chars` はタグを除いた1区間の目安文字数（既定80、スコープ付きタグ内は分割しません）、`pause_ms` は区間間の無音時間（既定250 ms、0で無音追加なし）です。`seconds=0` では各区間の長さを自動予測し、固定秒数は各区間に適用します。シードは先頭区間から1ずつ増えます。連結結果は1つの `AUDIO` として保存・試聴できます。
テキストのトークン長、参照上限、末尾のトリミング、音量正規化は公式推論の設定に従います。
各参照音声は1バッチのみ、ステレオは平均してモノラル化し、サンプルレートは公式コーデック側で変換します。
公式モデルの参照上限は120秒です。参照の短さやcaptionとの矛盾は音声品質に影響します。

本ノードはデフォルトでTTSモデルとコーデックを保持し、
同じmodel_name・device・precision・codec_device・実際のDynamic VRAM使用状態・LoRA設定での次回生成に再利用します。text・seed・mode・参照音声・caption・話者埋め込みを変えてもモデルの再ロードは不要です。
キャッシュはノード間で共有する1セットだけで、モデル・デバイス・精度を変えた場合は古いモデルを解放してからロードします。
`unload_after_generate=true`では保持済みモデルも利用したうえで生成後に解放します。推論エラー・キャンセル時もキャッシュを破棄します。

参照音声のエンコード結果は、保持中のランタイム内で直近32組までCPUメモリにキャッシュします。音声内容・サンプルレート・順序と正規化・長さ制限が同じ場合は、次回の生成で再エンコードを省略します。入力元のファイル名が変わっても音声内容が同じなら再利用でき、音声を編集すると再計算します。モデルの切り替え・メモリ解放・生成後のアンロードでこのキャッシュも破棄します。

Generateノード下部の **Release memory（メモリ解放）** ボタンでも、生成せずに保持中のTTSモデルとコーデックを解放できます。
クラシック表示・Nodes 2.0の両方に対応し、全Irodori Generateノードで共有しているキャッシュが対象です。
生成済みの音声は残り、次回の実生成ではモデルを再ロードします。生成・読み込み中は解放せず案内を表示するため、
完了またはキャンセル後に押してください。解放中・完了・保持なし・失敗の結果をボタン下に表示します。

Dynamic VRAM使用時は、TTS本体とテキスト／captionエンコーダーをCPU上で準備し、ComfyUIの`ModelPatcherDynamic`で管理します。
通常版と量子化版の両方が対象で、量子化された重みは圧縮形式を維持して転送します。他モデルの一括アンロードは行わず、
ComfyUIがVRAMの空きに応じて重みを退避します。退避後もモデルファイルを読み直さず再利用できます。
コーデックはこの管理の対象外で、`codec_device`で指定したデバイスに配置します。VRAMを節約する場合は既定の`cpu`を使用してください。
CPU側にはモデルを保持するためRAMが必要です。Dynamic VRAMも、すべての入力でメモリ不足を防ぐものではありません。

ComfyUI起動ログの`DynamicVRAM support detected and enabled`で本体の有効状態を確認できます。
`dynamic_vram=false`、本体で無効、またはCPU実行の場合はDynamic VRAMを使用しません。この場合は生成前にComfyUI管理の他モデルをアンロードし、
TTSモデルはComfyUIの自動退避の対象外となります。保持したTTSとコーデックはRelease memory（メモリ解放）ボタン、または`unload_after_generate=true`で解放できます。
ノードの設定だけでComfyUI本体のDynamic VRAMを有効化することはありません。
キャンセルはサンプリングの各ステップと推論の段階間で確認します。
モデルのダウンロード／ロードとコーデックの処理中は、その処理が戻るまでキャンセルが反映されない場合があります。

保存時にピークがフルスケールを超えた場合は、ファイルごとに全チャンネルを同じ比率で縮小し、音割れを抑えます。

### Attentionの設定

マスク付きAttentionは公式のSDPA優先順位を使用し、対応環境では任意のFlashAttention-3も使用できます。追加のAttentionパッケージのインストールは必須ではありません。
Generateノードの **Attentionバックエンド** で、生成ごとに方式を選択できます。

| 設定 | 動作 |
| --- | --- |
| `auto`（既定） | 対応する処理ではFlashAttention-3、その他はPyTorch SDPAを使用します。 |
| `sdpa` | PyTorch SDPAを使用します。 |
| `comfy_kitchen` | 対応GPUとマスク対応版のcomfy-kitchenがある場合にINT8 Attentionを使用します。利用できない場合はSDPAに切り替わります。 |

AttentionのINT8化はモデルの通常版・量子化版の選択と独立しています。バックエンドを切り替えてもモデルは再ロードされません。生成結果や速度はGPU・入力長・バックエンドにより変わる場合があります。可変長の入力でcuDNNの初回処理が遅い場合は、起動前に `IRODORI_SDPA_CUDNN=0` を設定すると、マスク付きSDPAの候補からcuDNNを外せます。


同梱ランタイムの`synthesize_batch`は、互換性のある複数リクエストを、異なる長さ・seedでまとめて生成できます。Generateノードは1回の実行で1件を生成し、複数のGenerateノードの実行を自動的にまとめるものではありません。


## モデル配置とネットワーク

通常の配置先は以下です。

```text
ComfyUI/models/irodori_tts/
  Irodori-TTS-v4.1-Small/
    model.safetensors
    tokenizer/tokenizer.json
    tokenizer/tokenizer_config.json
  Irodori-TTS-v4-Large/
    model.safetensors
    tokenizer/tokenizer.json
    tokenizer/tokenizer_config.json
  Irodori-TTS-v4-Large-Quantized/
    int8-weight-only/model.safetensors
    int4-weight-only/model.safetensors
    tokenizer/tokenizer.json
    tokenizer/tokenizer_config.json
  Irodori-TTS-v4.1-Small-Quantized/
    int8-weight-only/model.safetensors
    tokenizer/tokenizer.json
    tokenizer/tokenizer_config.json
  Semantic-DACVAE-Japanese-32dim/
    weights.pth
  Semantic-DACVAE-Japanese-32dim-Fast-Decoder/
    weights.pth
```

モデルの保存先はComfyUIが使用するモデルディレクトリの`irodori_tts/`です。モデルディレクトリを移動・リンクしている場合は、その設定に応じた場所に保存されます。
初回取得はSmall＋コーデックで合計約3.5 GB。Largeを選択した場合はLargeの重み約13.2 GBと同梱トークナイザーを取得します。
選択したモデルだけをダウンロードし、コーデックは共通のファイルを使用します。モデル・コーデックは固定リビジョンから取得します。
量子化版も選択したサブフォルダーの重みだけを取得し、トークナイザーは同じモデルの各量子化方式で共有します。
量子化モデルの重みはSmallで約813～906 MiB、Largeで約2,818～3,665 MiBです。
配置済みなら本ノードのモデル解決処理はネットワークアクセスしません。`allow_download=false`で不足時もダウンロードを禁止できます。
参照音声はローカルの一時WAVとして処理後に削除します。外部へ送信しません。

SilentCipherは必須依存に含めていません。未導入時は公式ランタイムが警告を出し、透かしなしで生成します。
別途導入済みの環境では公式ランタイムがSilentCipherを利用し、必要なファイルを初回に `ComfyUI/models/irodori_tts/SilentCipher/` に取得します。

## 検証

ComfyUIが使用するPython環境を有効にし、このリポジトリのディレクトリから実行します。`<ComfyUI本体のパス>`は`main.py`があるディレクトリの絶対パスに置き換えてください。

PowerShellの場合：

```powershell
$comfyRoot = '<ComfyUI本体のパス>'
$env:PYTHONPATH = $comfyRoot
python -m unittest discover -s tests -p 'test_*.py'
python tests/smoke_generate.py --comfy-root "$comfyRoot" --output-dir ./work/smoke
python tests/smoke_dynamic_vram.py --comfy-root "$comfyRoot" --model-name Irodori-TTS-v4.1-Small --output-dir ./work/dynamic-smoke
```

Bashの場合：

```bash
comfy_root='<ComfyUI本体のパス>'
PYTHONPATH="$comfy_root" python -m unittest discover -s tests -p 'test_*.py'
python tests/smoke_generate.py --comfy-root "$comfy_root" --output-dir ./work/smoke
python tests/smoke_dynamic_vram.py --comfy-root "$comfy_root" --model-name Irodori-TTS-v4.1-Small --output-dir ./work/dynamic-smoke
```

ポータブル版などvenvを有効にしない構成では、`python`をComfyUIが使用するPython実行ファイルに置き換えてください。PowerShellで引用符付きの実行ファイルパスを使う場合は、先頭に`&`を付けて呼び出します。スモークテストは実際にモデルをロードして音声を生成するため、モデルファイルと十分なメモリが必要です。Dynamic VRAM用テストには対応するCUDA環境が必要です。

スモークテストでは4モードを実行し、48 kHzの非無音・有限値のAUDIO出力を検証します。
参照テストは最初の合成音声を24 kHz・ステレオ化して使用します。
Dynamic VRAM用テストでは、CPU準備・GPU生成・重みの退避・モデルの再利用・生成後の解放を確認します。

Speaker Inversion・LoRAの構造的な動作確認には、次を実行できます。Small通常版の重みが必要です。`--quantized`を付ける場合はSmallの`int8-weight-only`重みも配置してください。

```sh
python tests/smoke_personalization.py --comfy-root "<ComfyUI本体のパス>" --output-dir ./work/personalization
```

このテストは合成した話者埋め込みとLoRAを出力先フォルダー内に作成し、生成・キャッシュ再利用・重み退避後の再生成・解放を確認します。学習済み話者の声質再現を評価するものではありません。対応するCUDA環境と`requirements.txt`の依存パッケージが必要です。

## 出典・ライセンス

- Irodori-TTS v5 Smallの通常版と公式量子化版は、いずれもモデルカードでMITライセンスと表示されています。利用条件も各カードに記載されています。[通常版](https://huggingface.co/Aratako/Irodori-TTS-v5-Small)・[公式量子化版](https://huggingface.co/Aratako/Irodori-TTS-v5-Small-Quantized)
- [公式モデル](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small)
- [Large公式モデル](https://huggingface.co/Aratako/Irodori-TTS-v4-Large)（モデルライセンス：Gemma）
- [Small公式量子化モデル](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small-Quantized)（MIT）
- [Large公式量子化モデル](https://huggingface.co/Aratako/Irodori-TTS-v4-Large-Quantized)（Gemma）
- [公式推論コード](https://github.com/Aratako/Irodori-TTS)
- [音声コーデック](https://huggingface.co/Aratako/Semantic-DACVAE-Japanese-32dim)
- [Fast Decoder (24 kHz)](https://huggingface.co/Aratako/Semantic-DACVAE-Japanese-32dim-Fast-Decoder)

ノードのコードはMITライセンスです。同梱コードの出典・変更点は`THIRD_PARTY.md`に記載しています。
モデルと依存ライブラリはそれぞれのライセンス・モデルカードに従います。


## 音声の保存・試聴

`Irodori TTS Save Audio`へGenerateの`audio`を接続します。保存後はノード内のプレーヤーで試聴でき、音声出力を別ノードへ接続することもできます。試聴は標準HTMLの`<audio controls>`を使用し、プレーヤー内で再生・シーク・音量・ミュートを操作できます。独立した音量スライダーは表示しません。音量操作は再生音量だけに反映し、保存ファイル・AUDIO出力には影響しません。クラシック表示／Nodes 2.0とも同じHTMLプレーヤーを使用します。音量操作の表示方法はブラウザーとプレーヤーの幅によって変わります。`examples/`内のすべてのサンプルに保存ノードを接続しています。

| 設定 | 内容 |
| --- | --- |
| `filename_prefix` | ファイル名の接頭辞。既定値 `Irodori_{yyyymmddhhmmss}` |
| `directory` | ComfyUIの`output/audio`からの相対ディレクトリ。既定値 `{yyyymmdd}`。空欄なら直下、`project/{yyyymmdd}`のような階層も指定可能 |
| `format` | `wav` / `mp3` / `flac` |
| `bitrate` | MP3の64／96／128／160／192／256／320 kbps。WAV・FLACでは使用しません |
| `bit_depth` | WAV・FLACの16／24bit。MP3では使用しません |

ファイル名とディレクトリの`{yyyymmddhhmmss}`・`{yyyymmdd}`・`{hhmmss}`を、保存ノードが実行された時点のローカル日時へ置換します。波括弧なしの同じ文字列も置換できます。バッチ内は同じ日時を使用します。
例：`output/audio/20260929/Irodori_20260929153045_00001.wav`。既存ファイルを上書きせず、連番を増やして保存します。

WAVのビットレートはサンプルレート・チャンネル数・ビット深度から決まり、FLACでは音声内容によって変わるため、固定ビットレート指定はMP3のみです。サンプルレートとチャンネル数は入力を維持します。MP3は対応レート（8～48 kHzの標準レート）のみ使用でき、32 kHz未満は160 kbps以下を指定してください。モノラル／ステレオと音声バッチに対応しています。
同じ入力を再実行した際、ComfyUIのキャッシュにより保存が省略される場合があります。再保存するには接頭辞などの入力を変更してください。

音声の保存にはComfyUIに付属するPyAVと`requirements.txt`に含まれるsoundfileを使用します。


## モデル一覧を手動で追加・変更する

カスタムノード直下の`models.json`を編集し、 **ComfyUIを再起動してブラウザーを再読み込み** してください。Generateの`model_name`はこのファイルの`models`順に表示されます。Pythonコードの変更は不要です。

通常版は`models`配列へ次のような項目を追加します（URLは使用する実際のリポジトリに置き換えてください）。

```json
{
  "model_name": "My-Irodori-Model",
  "url": "https://huggingface.co/OWNER/REPOSITORY"
}
```

- `model_name`：ノードの選択名兼ローカル保存フォルダー名。既存の名前と重複させず、`/`や`\`は含めないでください。
- `url`：Hugging FaceモデルリポジトリのトップURL。`/tree/main`やファイルのURLは使用しません。
- `revision`（省略可能）：コミットID・タグ・ブランチ。省略時は`main`。同梱のモデル設定では固定のコミットIDを指定しています。
- `default_model`：既定の選択名。量子化版を既定にする場合は展開後の`モデル名/方式`を指定します。

量子化版には`variants`を追加します。

```json
{
  "model_name": "My-Irodori-Quantized",
  "url": "https://huggingface.co/OWNER/REPOSITORY",
  "revision": "main",
  "variants": ["int8-weight-only", "int8-dynamic", "int4-weight-only"]
}
```

対応方式は`int8-weight-only`、`int8-dynamic`、`int4-weight-only`、`float8-weight-only`、`float8-dynamic`です。指定した方式のみが`My-Irodori-Quantized/int8-weight-only`のように表示されます。

追加するモデルは、このノードのIrodoriランタイムと互換性が必要です。通常版はリポジトリ直下に`model.safetensors`、量子化版は`方式/model.safetensors`、両方とも`tokenizer/`が必要です。任意のTTSモデルや、異なる構造の新バージョンが自動的に使えるわけではありません。

取得先は`models/irodori_tts/<model_name>/`です。必要なファイルが揃っている場合は再取得しないため、URLやrevisionを変更して別の重みを使う場合は、新しい`model_name`で追加してください。標準と高速コーデックのURLとrevisionはそれぞれ`codec`と`fast_codec`で指定します。通常は変更不要です。
設定の形式・名前の重複・未対応方式などに問題がある場合は、起動ログに`models.json`のパスと理由を表示します。JSONではコメントや末尾の余分なカンマは使用できません。


## ソースの配置

- `__init__.py`：ComfyUIが読み込む入口とWebディレクトリの指定
- `src/nodes/`：生成・参照音声読み込み・音声保存のノード実装
- `src/modules/`：モデル設定読み込み、量子化、Dynamic VRAM、HTTPルートなどの補助コード
- `src/modules/vendor/`：同梱したIrodori推論ランタイムとライセンス
- `web/`：JavaScriptによるノードUI
- `locales/`：英語・日本語のノード定義翻訳
- `models.json`：手動編集するモデル一覧
- `tests/`：テスト・動作確認用Python/JavaScript
- `examples/`：サンプルワークフロー
