# 一次性字段取数脚本（历史产物）。
# 原数据源 C:\Users\31186\.gemini\antigravity\brain\<会话>\steps\605*\output.txt
# 为旧机器/旧会话临时输出，2026-12-03 核实已不存在；如需复用，先从平台重新导出，再把路径填回 DATA_GLOB。
import json
import glob

DATA_GLOB = ""  # 旧 31186 会话路径已失效，留空；重新取数后在此填写
for f in glob.glob(DATA_GLOB):
    with open(f, 'r', encoding='utf-8') as file:
        data = json.load(file)
        if data.get('count', 0) > 0:
            dataset = data['results'][0]['dataset']['id']
            print(f"\nDataset: {dataset}")
            for r in data['results'][:15]:  # limit to 15 to avoid massive output
                print(f"{r['id']}: {r['description']}")
