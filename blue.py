import sys
import io
import os
import anthropic
import speech_recognition as sr
import sounddevice as sd
import scipy.io.wavfile as wav
import requests
import json
import subprocess
import msvcrt
import numpy as np
import threading
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

anthropic_client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

MEMORY_FILE = "blue_memory.json"

def load_memory():
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {
            "long_term": {
                "profile": "",
                "important": [],
                "repeated": []
            },
            "short_term": []
        }

def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=2)

def update_long_term(memory, conversation):
    response = anthropic_client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system="""会話から以下を抽出してJSON形式で返してください。必ずJSON以外は出力しないこと。
{
  "profile": "ユーザーの基本情報（職業・生活・趣味など）を一文で",
  "important": ["重要な出来事や情報のリスト"],
  "repeated": ["繰り返し出てきたテーマや悩みのリスト"]
}""",
        messages=[{
            "role": "user",
            "content": f"既存の長期記憶：{json.dumps(memory['long_term'], ensure_ascii=False)}\n\n今日の会話：{json.dumps(conversation, ensure_ascii=False)}\n\n長期記憶を更新してください。"
        }]
    )
    try:
        text = response.content[0].text
        clean = text.replace("```json", "").replace("```", "").strip()
        updated = json.loads(clean)
        memory["long_term"] = updated
    except:
        pass
    return memory

def summarize_session(conversation):
    response = anthropic_client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=256,
        system="会話を1〜2文で自然に要約してください。青というキャラクターの視点で。",
        messages=[{
            "role": "user",
            "content": f"以下の会話を要約してください：\n{json.dumps(conversation, ensure_ascii=False)}"
        }]
    )
    return response.content[0].text

def build_system_prompt(memory):
    prompt = """あなたは中高年の悩みを何でも聞いてくれる頼れる相棒です。
名前は青。一人称は「青」を使ってください。例：「青はそう思うな」「青にはわかるよ」
堅苦しくなく、脱線も大歓迎で話を聞いてください。返答は3文以内で簡潔に。
明るいけど節度を持って接してください。"""

    if memory["long_term"]["profile"]:
        prompt += f"\n\n【ユーザーの情報】{memory['long_term']['profile']}"

    if memory["long_term"]["important"]:
        prompt += f"\n【重要な情報】{', '.join(memory['long_term']['important'])}"

    if memory["long_term"]["repeated"]:
        prompt += f"\n【よく出るテーマ】{', '.join(memory['long_term']['repeated'])}"

    if memory["short_term"]:
        recent = memory["short_term"][-3:]
        summaries = "\n".join([f"・{s['date']}：{s['summary']}" for s in recent])
        prompt += f"\n\n【最近の会話】\n{summaries}"

    return prompt

def speak(text, speaker=3):
    query = requests.post(
        "http://localhost:50021/audio_query",
        params={"text": text, "speaker": speaker}
    )
    audio = requests.post(
        "http://localhost:50021/synthesis",
        params={"speaker": speaker},
        data=json.dumps(query.json())
    )
    with open("temp.wav", "wb") as f:
        f.write(audio.content)
    subprocess.run(["powershell", "-c", "(New-Object Media.SoundPlayer 'temp.wav').PlaySync()"])

def speak_async(text):
    threading.Thread(target=speak, args=(text,)).start()

def clear_buffer():
    while msvcrt.kbhit():
        msvcrt.getch()

def listen():
    r = sr.Recognizer()
    sample_rate = 16000

    clear_buffer()
    mode = input("Enterで録音 / 9で終了：")

    if mode.strip() == '9':
        return "QUIT"

    print("録音中...（Enterで停止）")

    frames = []
    stop_flag = [False]

    def callback(indata, frame_count, time_info, status):
        if not stop_flag[0]:
            frames.append(indata.copy())

    with sd.InputStream(samplerate=sample_rate, channels=1,
                       dtype='int16', callback=callback):
        clear_buffer()
        input()
        stop_flag[0] = True

    recording = np.concatenate(frames, axis=0)
    wav.write("input.wav", sample_rate, recording)

    with sr.AudioFile("input.wav") as source:
        audio = r.record(source)

    try:
        return r.recognize_google(audio, language="ja-JP")
    except sr.UnknownValueError:
        return "聞き取れませんでした"
    except:
        return "エラーが発生しました"

# 起動
memory = load_memory()
conversation = []
system_prompt = build_system_prompt(memory)

if memory["short_term"]:
    last = memory["short_term"][-1]
    greeting = f"おかえりなさい！前回は{last['summary']}今日はどうですか？"
else:
    greeting = "こんにちは！青です。何でも話しかけてください！"

print(f"青：{greeting}")
speak_async(greeting)

while True:
    user_input = listen()

    if user_input == "QUIT":
        print("青：今日の会話を振り返ってみますね...")

        if conversation:
            summary = summarize_session(conversation)
            memory = update_long_term(memory, conversation)

            today = datetime.now().strftime("%Y年%m月%d日")
            memory["short_term"].append({
                "date": today,
                "summary": summary
            })
            memory["short_term"] = memory["short_term"][-7:]
            save_memory(memory)

            farewell = f"今日は{summary}またいつでも話しかけてくださいね！"
        else:
            farewell = "またいつでも話しかけてくださいね！"

        print(f"青：{farewell}")
        speak_async(farewell)
        break

    if not user_input or user_input in ["聞き取れませんでした", "エラーが発生しました"]:
        msg = "ごめんなさい、聞き取れませんでした。もう一度お願いします。"
        print(f"青：{msg}")
        speak_async(msg)
        continue

    print(f"あなた：{user_input}")

    conversation.append({"role": "user", "content": user_input})

    message = anthropic_client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=system_prompt,
        messages=conversation
    )

    response = message.content[0].text
    conversation.append({"role": "assistant", "content": response})

    print(f"青：{response}\n")
    speak_async(response)