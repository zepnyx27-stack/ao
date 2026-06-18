# 青 (Ao)

中高年の悩みを何でも聞いてくれる音声会話AIアシスタントです。

## 機能

- マイクで話しかけると音声で返答します
- 会話の記憶を保持し、次回起動時に続きから話せます
- VOICEVOX を使った音声合成に対応しています

## 必要なもの

- Python 3.8+
- [VOICEVOX](https://voicevox.hiroshiba.jp/)（音声合成エンジン）
- Anthropic API キー

## セットアップ

```bash
pip install anthropic speechrecognition sounddevice scipy numpy requests
```

環境変数にAPIキーを設定してください：

```cmd
set ANTHROPIC_API_KEY=your_api_key_here
```

## 起動方法

VOICEVOXを起動した状態で：

```cmd
python blue.py
```

- `Enter` キーで録音開始・停止
- `9` を入力して Enter で終了
