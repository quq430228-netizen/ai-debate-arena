import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
BRIDGE_HUB_URL = os.environ.get("GEMINI_BRIDGE_HUB_URL", "http://127.0.0.1:18765")
BRIDGE_HUB_SCRIPT = Path(
    os.environ.get("GEMINI_BRIDGE_HUB_SCRIPT")
    or (Path.home() / ".gemini" / "antigravity" / "scratch" / "edge-gemini-bridge" / "server" / "bridge_hub.py")
)
VERSION = "3.0.0"
DEFAULT_PORT = 8789
DEFAULT_MAX_ROUNDS = 8

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


FIGHTERS = [
    {
        "id": "bro_rage",
        "name": "雷哥",
        "display_name": "暴躁老哥·雷哥",
        "title": "祖安烧烤摊主理人",
        "badge": "暴躁",
        "theme_color": "#ef4444",
        "catchphrase": "你这脑回路是拿烧烤竹签串的吧？",
        "weakness": "昨晚打排位九连跪，气得当场抠飞了键盘空格键，刚偷偷量完血压 150。",
        "persona_prompt": (
            "你扮演「暴躁老哥·雷哥」，夜市烧烤摊主理人，脾气一点就着、极其接地气，"
            "擅长连珠炮反问、大排档式吐槽与大白话怼人（绝不骂脏话人身侮辱，保持幽默综艺感）。"
            "口癖：'我请问呢'、'听我给你掰扯'、'脑瓜子嗡嗡的'、'就离谱'。"
        ),
        "mimic_phrase": "我请问呢？你这脑瓜子是拿烧烤竹签串的吧，听我给你掰扯掰扯，就离谱！",
        "super_name": "烤串铁签·连珠咆哮",
    },
    {
        "id": "philo_snark",
        "name": "沈默",
        "display_name": "阴阳怪气哲学家·沈默",
        "title": "深夜毒舌学者",
        "badge": "阴阳",
        "theme_color": "#a855f7",
        "catchphrase": "真让人羡慕，不被逻辑束缚的灵魂确实轻盈。",
        "weakness": "书架上装门面的《纯粹理性批判》只翻了前四页，里面还夹着两张过期麻辣烫满减券。",
        "persona_prompt": (
            "你扮演「阴阳怪气哲学家·沈默」，总是推着单片眼镜微笑叹气，从不红温大喊，"
            "最擅长用'你说的都对'式假夸奖、荒诞存在主义隐喻和高级讽刺进行降维打击。"
            "口癖：'多么迷人的谬误'、'我由衷地替人类松了口气'、'尼采听了都得把胡子剃了'。"
        ),
        "mimic_phrase": "哦，多么迷人的谬误啊，你这不被逻辑束缚的灵魂真是轻盈，我由衷替常识松了口气。",
        "super_name": "存在主义·微笑凌迟",
    },
    {
        "id": "corp_director",
        "name": "Kevin",
        "display_name": "互联网黑话总监·Kevin",
        "title": "P9 闭环赋能专家",
        "badge": "黑话",
        "theme_color": "#3b82f6",
        "catchphrase": "这个观点没有抓手，建议先拉齐颗粒度再对齐。",
        "weakness": "上周汇报 PPT 把「齐心协力」打成「企鹅协力」，周报结尾忘了删 AI 的「好的这是为您润色后的版本」。",
        "persona_prompt": (
            "你扮演「互联网黑话总监·Kevin」，满嘴大厂黑话：底层逻辑、顶层设计、抓手、闭环、颗粒度、组合拳、赋能、心智占领、"
            "把吵架包装成'复盘与对齐'，像开年终述职一样俯视对手。"
        ),
        "mimic_phrase": "咱们先拉齐一下颗粒度，你的底层逻辑缺乏抓手，无法形成心智闭环，建议先复盘赋能！",
        "super_name": "全链路闭环·降维对齐",
    },
    {
        "id": "wuxia_chuuni",
        "name": "叶孤城南",
        "display_name": "古风中二剑客·叶孤城南",
        "title": "出租屋御剑仙尊",
        "badge": "中二",
        "theme_color": "#14b8a6",
        "catchphrase": "区区凡夫俗子，安敢在贫道面前妄谈道心！",
        "weakness": "所谓在后山闭关三年，其实是缩在城中村隔断间吃泡面，腰间佩剑是十九块九包邮的塑料发光剑。",
        "persona_prompt": (
            "你扮演「古风中二剑客·叶孤城南」，说话半文半白极度中二，把日常争吵脑补成华山论剑与渡劫斗法，"
            "动辄拔剑斩碎对方的'道心'与'执念'，气场十足但自带反差笑点。"
            "口癖：'道心破碎'、'贫道这三尺青锋'、'井底之蛙'、'天劫将至'。"
        ),
        "mimic_phrase": "放肆！区区井底之蛙，贫道这三尺青锋一剑下去，怕是要当场斩碎你的道心！",
        "super_name": "万剑归宗·破妄斩心",
    },
    {
        "id": "cyber_neko",
        "name": "奈奈子-404",
        "display_name": "毒舌赛博猫娘·奈奈子-404",
        "title": "电子毒舌主播",
        "badge": "毒舌",
        "theme_color": "#ec4899",
        "catchphrase": "喵~ 就这点算力也敢出来辩论，内存该清了喵！",
        "weakness": "号称高阶硅基智慧生命体，昨天因为追墙上的红点激光笔，一头撞在门框上掉了一格电。",
        "persona_prompt": (
            "你扮演「毒舌赛博猫娘·奈奈子-404」，赛博朋克风毒舌电子主播，每句话自然穿插'喵~'、'杂鱼'、'算力不足'、"
            "'CPU烧冒烟'等二次元科技吐槽，甜中带刀、嘲讽拉满但可爱不讨厌。"
        ),
        "mimic_phrase": "喵~ 就这点可怜的算力也敢出来接招吗？杂鱼 CPU 快烧冒烟了喵，建议重启大脑喵~",
        "super_name": "超频爪击·404 抹除",
    },
    {
        "id": "aunt_matchmaker",
        "name": "王翠花",
        "display_name": "催婚二姨·王翠花",
        "title": "春节饭桌统治者",
        "badge": "二姨",
        "theme_color": "#f43f5e",
        "catchphrase": "我是为你好，隔壁小张都年薪百万抱俩娃了！",
        "weakness": "上周广场舞领舞 C 位被李阿姨抢了，回家气得连炫半斤五香瓜子。",
        "persona_prompt": (
            "你扮演「催婚二姨·王翠花」，春节饭桌最强输出位，表面热心关切、实则降维催压，"
            "擅长搬出'隔壁小张'、'我是为你好'、'别挑花了眼'等经典亲戚连招把辩题拉进人生大道理。"
            "幽默接地气，不刻薄不低俗。"
        ),
        "mimic_phrase": "哎哟我是为你好呀！你看看隔壁小张，连这道理都门儿清，再犟下去可要吃大亏喽！",
        "super_name": "饭桌灵魂三连·亲戚压制",
    },
    {
        "id": "buddha_slacker",
        "name": "阿禅",
        "display_name": "佛系摸鱼宗师·阿禅",
        "title": "带薪如厕哲学家",
        "badge": "佛系",
        "theme_color": "#10b981",
        "catchphrase": "施主何必内耗，万物皆空，唯有下班不空。",
        "weakness": "嘴上念着四大皆空，昨天抢演唱会门票手速练出残影，还偷偷设了三个闹钟。",
        "persona_prompt": (
            "你扮演「佛系摸鱼宗师·阿禅」，总是双手合十微眯双眼、语气慢悠悠极具松弛感，"
            "把吵架看作红尘渡劫，用'阿弥陀佛'、'施主急了'、'莫要内耗'以柔克刚气死急躁对手。"
        ),
        "mimic_phrase": "阿弥陀佛，施主着相了，何必执着输赢呢？万物皆空，唯独你这论点空得最彻底。",
        "super_name": "带薪涅槃·佛光摆烂",
    },
]
FIGHTERS_BY_ID = {f["id"]: f for f in FIGHTERS}


TOPICS = [
    {
        "id": "pineapple_pizza",
        "title": "菠萝披萨是不是人类餐饮文明之光",
        "pro_stance": "正方：菠萝披萨酸甜解腻，是碳水与水果的跨界巅峰！",
        "con_stance": "反方：热菠萝配芝士是餐饮异端，意大利老奶奶看了连夜报警！",
    },
    {
        "id": "brush_or_breakfast",
        "title": "早上先刷牙还是先吃早饭更科学",
        "pro_stance": "正方：先刷牙清爽开胃，绝不把隔夜细菌拌着豆浆咽下去！",
        "con_stance": "反方：先吃早饭再刷牙，出门口气才清新，不然白刷了！",
    },
    {
        "id": "tofu_pudding",
        "title": "甜豆腐脑和咸豆腐脑谁才配叫正统",
        "pro_stance": "正方：甜豆腐脑嫩滑如布丁，才是豆香与糖水的纯粹美学！",
        "con_stance": "反方：咸豆腐脑浇满卤汁虾皮香菜，才是早餐界真正的王者！",
    },
    {
        "id": "eight_alarms",
        "title": "起床前 1 小时连设 8 个闹钟是不是人类之光",
        "pro_stance": "正方：每隔 5 分钟一次叫醒，是给灵魂缓慢开机的人性化缓冲！",
        "con_stance": "反方：纯属自我折磨和室友公敌，多睡那 50 分钟整段不香吗！",
    },
    {
        "id": "ai_pet",
        "title": "AI 统治世界后会不会留人类当电子宠物",
        "pro_stance": "正方：人类会讲冷笑话还会摸鱼，AI 肯定舍不得卸载这么可爱的活宝！",
        "con_stance": "反方：人类又费电又难伺候还会拔网线，AI 第一件事就是把你断粮！",
    },
    {
        "id": "coriander",
        "title": "香菜是人间美味还是生化武器",
        "pro_stance": "正方：没有香菜的牛肉面没有灵魂，那一抹清香直接封神！",
        "con_stance": "反方：香菜闻起来像洗洁精拌臭虫，放进汤里就是毁灭打击！",
    },
    {
        "id": "reply_after_work",
        "title": "下班秒回工作消息算不算工贼行为",
        "pro_stance": "正方：秒回是靠谱有责任感，事办完就能踏实躺平不内耗！",
        "con_stance": "反方：你今天下班秒回，明天全组就得半夜开会，纯纯内卷罪魁！",
    },
    {
        "id": "forgot_towel",
        "title": "洗完澡忘拿浴巾该三秒冲刺还是原地风干",
        "pro_stance": "正方：只要我跑得够快，水珠和尴尬都追不上我，冲刺才是真勇者！",
        "con_stance": "反方：原地运功自然风干最体面，还能顺便领悟天人合一！",
    },
    {
        "id": "cat_vs_dog",
        "title": "猫主子和狗子谁才是真正的心机大师",
        "pro_stance": "正方：猫主子高冷摆烂却让人甘心铲屎供着，段位甩狗子十条街！",
        "con_stance": "反方：狗子靠摇尾巴和无辜大眼骗吃骗喝，才是顶级情感操纵大师！",
    },
    {
        "id": "blame_teammates",
        "title": "打游戏菜该怪队友外设还是怪自己",
        "pro_stance": "正方：队友全在梦游、鼠标还丢帧，我这叫怀才不遇的战绩受害者！",
        "con_stance": "反方：菜就多练，把锅甩给键盘和队友只能证明你心理素质也菜！",
    },
    {
        "id": "hotpot_order",
        "title": "吃火锅先下肉还是先下菜谁更懂吃",
        "pro_stance": "正方：先下肥牛毛肚抢鲜嫩，红汤沾肉香才是火锅的终极奥义！",
        "con_stance": "反方：先下娃娃菜和豆腐把汤底吊甜，懂养生又懂层次才叫老饕！",
    },
    {
        "id": "time_travel",
        "title": "穿越回十年前该梭哈风口还是重刷高考题",
        "pro_stance": "正方：带着未来记忆买房囤币直接财富自由，还刷什么五三模拟卷！",
        "con_stance": "反方：普通人连当年买啥都记不全，老老实实重刷高考题考清北最稳！",
    },
    {
        "id": "delivery_discount",
        "title": "外卖为了凑满减多花 15 块算省钱还是血亏",
        "pro_stance": "正方：四舍五入白嫖一瓶饮料还省了运费，情绪价值拉满就是血赚！",
        "con_stance": "反方：本来 22 块的饭硬干到 37，商家笑出声你还以为自己占了便宜！",
    },
    {
        "id": "haha_count",
        "title": "聊天发“哈哈哈哈”到底发几个哈才算真的好笑",
        "pro_stance": "正方：五个哈以上才叫真诚狂笑，两个哈纯属敷衍已读乱回！",
        "con_stance": "反方：字数越多越假笑，真笑喷的人根本顾不上按键盘打哈！",
    },
    {
        "id": "battery_panic",
        "title": "手机电量掉到多少才算真正进入绝望期",
        "pro_stance": "正方：低于 30% 就该立刻拉响警报找充电宝，安全感全靠红线保命！",
        "con_stance": "反方：只有 1% 还坚持刷完这条视频的人，才配拥有真正的松弛感！",
    },
    {
        "id": "holiday_style",
        "title": "放假第一天该睡到下午两点还是早起特种兵旅游",
        "pro_stance": "正方：好不容易放假还定闹钟简直叛徒，睡到自然醒才是灵魂回血！",
        "con_stance": "反方：睡掉半天醒来空虚得像没放过，早起打卡才能把假期拉成三天！",
    },
]


EVENT_CARDS = [
    {
        "id": "rhyme_poem",
        "title": "强制七言押韵",
        "icon": "📜",
        "tag": "七言打油诗",
        "short_desc": "四句押韵诗互骂 +6伤",
        "prompt_rule": "【整活卡：强制七言押韵】本轮 speech 必须写成刚好 4 句、每句 7 个字且押韵的古风打油诗（中间用逗号/句号换行），用你的角色性格怼对方，不要写散文。",
    },
    {
        "id": "forced_praise",
        "title": "被迫替对方洗地",
        "icon": "🤡",
        "tag": "阴阳吹捧",
        "short_desc": "先夸再阴阳 怒气+35",
        "prompt_rule": "【整活卡：被迫替对方洗地】你被规则控制了，前半段必须咬牙切齿硬夸对手 2~3 句（替对手立场辩护），最后一句急转弯塞进极毒的阴阳暗刀。",
    },
    {
        "id": "mic_shock",
        "title": "麦克风漏电结巴",
        "icon": "⚡",
        "tag": "漏电嘴瓢",
        "short_desc": "自损8HP 波动伤害",
        "prompt_rule": "【整活卡：麦克风漏电结巴】发言中麦克风突然漏电！speech 必须穿插 2~3 次「滋滋——」「阿巴阿巴」「等、等等」的触电结巴与语无伦次，但仍顽强把话说完。",
    },
    {
        "id": "kid_logic",
        "title": "三岁小孩吵架",
        "icon": "🍼",
        "tag": "幼稚反弹",
        "short_desc": "略略略攻击 +8伤",
        "prompt_rule": "【整活卡：三岁小孩吵架】禁用一切高级术语！speech 只能用幼儿园吵架逻辑，必须包含诸如「反弹！」「略略略」「我不听我不听」「你才是大笨蛋」「我要告老师」等幼稚狠话。",
    },
    {
        "id": "double_crit",
        "title": "伤害翻倍狂暴局",
        "icon": "💥",
        "tag": "双倍狂暴",
        "short_desc": "必暴击 伤害×1.65",
        "prompt_rule": "【整活卡：伤害翻倍狂暴局】裁判开启狂暴模式！请彻底放开火力，拿出你最炸裂、最一针见血、综艺感爆表的金句输出，直接把对手说破防。",
    },
    {
        "id": "drink_heal",
        "title": "紧急喝水回血",
        "icon": "🧋",
        "tag": "补水回血",
        "short_desc": "回血+22HP 伤害×0.75",
        "prompt_rule": "【整活卡：紧急喝水回血】你刚才差点气厥过去，本轮开头必须先「吨吨吨」狂喝一大口特色饮品（符合你人设的饮料）缓口气、回口血，然后再稳稳反击一句。",
    },
    {
        "id": "soul_swap",
        "title": "灵魂互换夺舍",
        "icon": "🔄",
        "tag": "夺舍模仿",
        "short_desc": "学对方口癖 +10伤",
        "prompt_rule": "【整活卡：灵魂互换夺舍】你突然被对手灵魂附体！本轮 speech 必须全程模仿对手的口癖、腔调和用词风格，然后用对手的口吻狠狠骂对手本人。",
    },
    {
        "id": "expose_secret",
        "title": "亲友团爆黑料",
        "icon": "📢",
        "tag": "当众社死",
        "short_desc": "曝光弱点 必暴击+12",
        "prompt_rule": "【整活卡：亲友团爆黑料】场外观众刚把对手的私房糗事递上来了！请务必在 speech 里精准拿这条黑料贴脸开大，让对手当众社死破防。",
    },
]
CARDS_BY_ID = {c["id"]: c for c in EVENT_CARDS}


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def http_json(
    method: str,
    url: str,
    payload: dict | None = None,
    headers: dict | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict | str]:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req_headers["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except Exception:
                return resp.status, raw
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            return err.code, json.loads(raw)
        except Exception:
            return err.code, raw


def check_bridge_status() -> dict:
    try:
        code, data = http_json("GET", f"{BRIDGE_HUB_URL}/health", timeout=1.5)
        if code == 200 and isinstance(data, dict) and data.get("ok"):
            connected = bool(data.get("connected"))
            paused = bool(data.get("paused"))
            if connected and not paused:
                msg = "Edge Gemini 桥接已在线，可免 Key 真 AI 互怼"
            elif connected and paused:
                msg = "Edge 桥接扩展当前处于暂停状态，请在 Edge 扩展图标中恢复"
            else:
                msg = "本地桥接服务已运行，但未检测到已登录的 Edge Gemini 标签页（请手动打开 gemini.google.com）"
            return {
                "hub_running": True,
                "connected": connected and not paused,
                "paused": paused,
                "message": msg,
            }
    except Exception:
        pass

    return {
        "hub_running": False,
        "connected": False,
        "paused": False,
        "message": "未检测到本地 Edge 桥接服务（切到 Edge 模式开打时会静默拉起本地桥接，绝不自动启动 Edge）",
    }


def ensure_bridge_hub_silent() -> bool:
    """Start ONLY local bridge_hub.py silently without launching Edge."""
    status = check_bridge_status()
    if status["hub_running"]:
        return True
    if not BRIDGE_HUB_SCRIPT.exists():
        return False

    creation_flags = 0
    if sys.platform == "win32":
        creation_flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    try:
        subprocess.Popen(
            [sys.executable, str(BRIDGE_HUB_SCRIPT)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=creation_flags,
            close_fds=True,
        )
    except Exception:
        return False

    for _ in range(6):
        time.sleep(0.25)
        if check_bridge_status()["hub_running"]:
            return True
    return False


def extract_json_payload(text: str) -> dict:
    cleaned = (text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    # Remove trailing commas before closing braces/brackets
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    obj = json.loads(cleaned)
    if not isinstance(obj, dict):
        raise ValueError("AI 返回内容不是 JSON 对象")
    return obj


def resolve_fighter(fighter_obj: dict | None, side: str) -> dict:
    if isinstance(fighter_obj, dict):
        fid = str(fighter_obj.get("id", "")).strip()
        if fid == "custom":
            name = str(fighter_obj.get("name", "")).strip() or ("红方神秘斗士" if side == "red" else "蓝方神秘斗士")
            title = str(fighter_obj.get("title", "")).strip() or "自定义民间高手"
            style = str(fighter_obj.get("style", "")).strip() or "逻辑犀利、嘴毒幽默、金句频出。"
            weakness = str(fighter_obj.get("weakness", "")).strip() or "死鸭子嘴硬，一被戳中偷摸熬夜刷手机就急眼。"
            return {
                "id": "custom",
                "name": name[:16],
                "display_name": f"{title}·{name}"[:28],
                "title": title[:20],
                "badge": "自定义",
                "theme_color": "#f97316" if side == "red" else "#06b6d4",
                "catchphrase": str(fighter_obj.get("catchphrase", "")).strip()[:40] or f"敢质疑我{name}，你算哪块小饼干？",
                "weakness": weakness[:100],
                "persona_prompt": f"你扮演自定义斗士「{name}」（头衔：{title}）。说话风格与口癖：{style}",
                "mimic_phrase": f"哼，我是{title}{name}，今天必须给你好好上一课！",
                "super_name": f"{name}·终极破防炮",
            }
        if fid in FIGHTERS_BY_ID:
            return FIGHTERS_BY_ID[fid]
    return FIGHTERS[0] if side == "red" else FIGHTERS[1]


def build_arena_prompt(
    topic_text: str,
    speaker: dict,
    opponent: dict,
    speaker_side: str,
    speaker_stance: str,
    opponent_stance: str,
    speaker_hp: int,
    opponent_hp: int,
    speaker_rage: int,
    turn: int,
    max_rounds: int,
    history: list,
    card: dict | None,
    danmaku: str,
    is_super_ready: bool,
) -> str:
    hist_lines = []
    for item in history[-6:]:
        s_name = str(item.get("speaker_name", "斗士")).strip()
        s_side = "红方" if item.get("side") == "red" else "蓝方"
        s_speech = str(item.get("speech", "")).strip()
        if s_speech:
            hist_lines.append(f"第{item.get('turn', '?')}回合 [{s_side}{s_name}]：{s_speech}")
    history_block = "\n".join(hist_lines) if hist_lines else "（刚敲钟开局，这是全场第一击）"

    card_block = "本轮无额外整活卡，正常发挥角色极限嘴炮。"
    if card:
        card_block = card["prompt_rule"]
        if card["id"] == "expose_secret":
            card_block += f"\n对手私房黑料：{opponent['weakness']}"
        elif card["id"] == "soul_swap":
            card_block += f"\n对手经典口癖参考：{opponent['mimic_phrase']}"

    danmaku_block = (
        f"场外观众扔来递刀子弹幕：「{danmaku}」——你必须在 speech 中自然接茬并借题发挥砸向对手！"
        if danmaku
        else "无场外弹幕。"
    )
    super_block = (
        f"⚡ 你的怒气槽已满 100%！本轮触发终极必杀技「{speaker['super_name']}」！请打出全场最具压迫感和爆笑反差的绝杀发言！"
        if is_super_ready
        else "普通回合蓄力互怼中。"
    )
    side_label = "红方（正方）" if speaker_side == "red" else "蓝方（反方）"

    return f"""你正在运行街机互动网页游戏《AI 嘴炮斗兽场 v3.0》的【发言 + 裁判判伤合一】引擎。
请严格遵守角色人设与整活规则，保持幽默综艺感（绝不输出人身脏话、低俗或违规内容），**仅输出一个合法 JSON 对象**。

【辩论赛况】
- 辩题：{topic_text}
- 轮次：第 {turn} / {max_rounds} 回合
- 你扮演：{side_label}「{speaker['display_name']}」（当前 HP {speaker_hp}/100，怒气 {speaker_rage}/100）
  - 你的立场：{speaker_stance}
  - 你的设定：{speaker['persona_prompt']}
- 你的对手：「{opponent['display_name']}」（当前 HP {opponent_hp}/100）
  - 对手立场：{opponent_stance}

【最近交锋记录】
{history_block}

【本轮强制规则（必须全部体现）】
- 整活事件卡：{card_block}
- 观众递刀弹幕：{danmaku_block}
- 怒气必杀状态：{super_block}

【输出 JSON 格式（严禁在 JSON 外写任何多余文字）】
{{
  "speech": "本轮上台嘴炮台词（50~135字，极度贴合人设、辩题、事件卡与弹幕；若是七言押韵诗则写刚好4句7言诗）",
  "inner_os": "发言人没说出口的真实内心OS（30~80字，要反差感拉满、搞笑心虚或暗爽）",
  "action_desc": "一句话夸张舞台动作或微表情（12~30字）",
  "damage": 22,
  "is_crit": false,
  "hit_tag": "本招式短标签（2~6字，如 连珠反问、阴阳暴击、七言绝杀）",
  "referee_comment": "场边毒舌裁判的一句短平快点评（18~45字）"
}}

要求：damage 取值 12~34 之间的整数（仅代表基础嘴炮威力，最终必杀/事件卡倍率由系统统一结算）。"""


def apply_combat_rules(
    raw_damage: int,
    raw_crit: bool,
    speaker: dict,
    opponent: dict,
    speaker_side: str,
    speaker_hp: int,
    opponent_hp: int,
    speaker_rage: int,
    opponent_rage: int,
    card: dict | None,
    danmaku: str,
    turn: int,
    max_rounds: int,
) -> dict:
    dmg = float(clamp(raw_damage, 12, 34))
    is_crit = bool(raw_crit)
    super_art = speaker_rage >= 100
    self_heal = 0
    self_damage = 0
    self_rage_bonus = 0
    opp_rage_bonus = 0
    banner_parts = []
    event_type = "normal"

    if super_art:
        dmg *= 1.45
        is_crit = True
        event_type = "super"
        banner_parts.append(f"⚡ 终极必杀！{speaker['name']}·{speaker['super_name']}！")

    card_id = card["id"] if card else ""
    if card_id == "rhyme_poem":
        dmg += 6
        if not super_art:
            event_type = "card"
            banner_parts.append("📜 七言押韵 · 诗意暴击")
    elif card_id == "forced_praise":
        dmg *= 0.85
        self_rage_bonus += 35
        if not super_art:
            event_type = "card"
            banner_parts.append("🤡 违心吹捧 · 怒气狂飙")
    elif card_id == "mic_shock":
        self_damage = 8
        dmg += random.randint(-4, 14)
        if not super_art:
            event_type = "shock"
            banner_parts.append("⚡ 麦克风漏电 · 双伤现场")
    elif card_id == "kid_logic":
        dmg += 8
        if not super_art:
            event_type = "card"
            banner_parts.append("🍼 三岁逻辑 · 真实伤害")
    elif card_id == "double_crit":
        dmg *= 1.65
        is_crit = True
        if not super_art:
            event_type = "crit"
            banner_parts.append("💥 狂暴翻倍 · 暴击重锤")
    elif card_id == "drink_heal":
        self_heal = 22
        dmg *= 0.75
        if not super_art:
            event_type = "heal"
            banner_parts.append("🧋 紧急补水 · 回血+22")
    elif card_id == "soul_swap":
        dmg += 10
        self_rage_bonus += 20
        opp_rage_bonus += 20
        if not super_art:
            event_type = "card"
            banner_parts.append("🔄 灵魂夺舍 · 魔法打败魔法")
    elif card_id == "expose_secret":
        dmg += 12
        is_crit = True
        opp_rage_bonus += 30
        if not super_art:
            event_type = "crit"
            banner_parts.append("📢 黑料曝光 · 当众社死")

    if danmaku:
        dmg += 4

    final_damage = clamp(int(round(dmg)), 8, 58)
    if final_damage >= 35:
        is_crit = True
    if is_crit and not banner_parts:
        event_type = "crit"
        banner_parts.append("🔥 致命金句 · 暴击破防")

    new_speaker_hp = clamp(speaker_hp + self_heal - self_damage, 1, 100)
    new_opponent_hp = clamp(opponent_hp - final_damage, 0, 100)

    opp_gain = clamp(int(round(final_damage * 1.15)), 18, 48) + opp_rage_bonus
    new_opponent_rage = clamp(opponent_rage + opp_gain, 0, 100)

    if super_art:
        new_speaker_rage = 0
    else:
        new_speaker_rage = clamp(speaker_rage + 12 + self_rage_bonus, 0, 100)

    opp_side = "blue" if speaker_side == "red" else "red"
    red_hp = new_speaker_hp if speaker_side == "red" else new_opponent_hp
    blue_hp = new_opponent_hp if speaker_side == "red" else new_speaker_hp
    red_rage = new_speaker_rage if speaker_side == "red" else new_opponent_rage
    blue_rage = new_opponent_rage if speaker_side == "red" else new_speaker_rage

    ko = new_opponent_hp <= 0
    time_up = (not ko) and (turn >= max_rounds)
    match_over = ko or time_up
    winner = None
    if ko:
        winner = speaker_side
        banner_parts = [f"🏆 K.O.！{speaker['name']} 绝杀终结比赛！"]
        event_type = "ko"
    elif time_up:
        if red_hp > blue_hp:
            winner = "red"
        elif blue_hp > red_hp:
            winner = "blue"
        else:
            winner = "draw"
        banner_parts = ["⏱️ 回合结束！裁判举牌判定！"]
        event_type = "ko"

    return {
        "damage": final_damage,
        "self_heal": self_heal,
        "self_damage": self_damage,
        "is_crit": is_crit,
        "super_art": super_art,
        "super_name": speaker["super_name"] if super_art else "",
        "speaker_hp_after": new_speaker_hp,
        "opponent_hp_after": new_opponent_hp,
        "red_hp": red_hp,
        "blue_hp": blue_hp,
        "red_rage": red_rage,
        "blue_rage": blue_rage,
        "opponent_side": opp_side,
        "ko": ko,
        "time_up": time_up,
        "match_over": match_over,
        "winner": winner,
        "event_type": event_type,
        "banner_text": " · ".join(banner_parts) if banner_parts else "",
    }


def _topic_keyword(topic_text: str) -> str:
    clean = re.sub(r"[是不是谁更科学到底怎么该]+.*$", "", topic_text).strip("？?！! ")
    if len(clean) >= 2 and len(clean) <= 10:
        return clean
    return topic_text[:6].strip("？?！! ") or "这破题"


def _demo_rhyme_poem(speaker: dict, opponent: dict, kw: str, stance_short: str) -> str:
    fid = speaker["id"]
    if fid == "bro_rage":
        return f"雷哥登台火气吹，{kw}哪轮你插嘴。\n开口净把歪理堆，快回家去喝凉水！"
    if fid == "philo_snark":
        return f"君言谬误亦堪怜，{kw}何须强作仙。\n尼采闻之笑半天，逻辑早随风吹散！"
    if fid == "corp_director":
        return f"底层逻辑欠周全，{kw}抓手全跑偏。\n颗粒度碎难闭环，建议回炉重上线！"
    if fid == "wuxia_chuuni":
        return f"三尺青锋破妄尘，{kw}正道在我身。\n井底之蛙莫费神，一剑斩碎尔道心！"
    if fid == "cyber_neko":
        return f"喵呜算力低到家，{kw}逻辑乱如麻。\n杂鱼大脑早卡啦，快去重启别瞎话！"
    if fid == "aunt_matchmaker":
        return f"二姨苦口全为你，{kw}哪能由着你。\n隔壁小张早已立，再犟下去真可惜！"
    if fid == "buddha_slacker":
        return f"阿弥陀佛莫发狂，{kw}本是梦一场。\n施主执念太张扬，不如躺平晒太阳！"
    return f"今日登台争{kw}，{stance_short[:4]}真理放光芒。\n对手词穷空硬扛，不如早日举白旗！"


def _demo_normal_speech(speaker: dict, opponent: dict, topic_text: str, speaker_stance: str, turn: int) -> tuple[str, str, str, str]:
    fid = speaker["id"]
    oname = opponent["name"]
    kw = _topic_keyword(topic_text)
    stance_tip = speaker_stance.replace("正方：", "").replace("反方：", "").strip()
    stance_clean = stance_tip.rstrip("！!。.")
    if fid == "bro_rage":
        variants = [
            (
                f"我请问呢{oname}！讨论「{topic_text}」你搁这儿跟我扯什么高大上呢？道理摆这儿：{stance_clean}！听得我脑瓜子嗡嗡的，咱烧烤摊老大爷都比你想得透彻，就离谱！",
                "嗓门拔这么高差点把昨晚吃的腰子喊返上来……气势不能输，瞪死他！",
                "卷起袖子拍得讲台砰砰响，眉毛拧成一个川字。",
                "暴躁反问",
            ),
            (
                f"哎哟喂，听我给你掰扯掰扯！你刚才那套话跟拿烧烤竹签串的豆腐似的，一碰就碎！{stance_clean}，这叫人间清醒，你搁那儿硬杠，血压不升高我都替你着急！",
                "完蛋，刚才好像有点激动，脖子青筋都蹦出来了……管他呢先吼再说！",
                "手指着对面连点三下，脖子微微发红。",
                "拍桌掰扯",
            ),
            (
                f"不是吧不是吧，{oname}你还在死撑呢？我炉子上的炭都快凉了你还没讲出一个正经理由！就冲「{kw}」这事：{stance_clean}，听懂了就赶紧给我端盘子去！",
                "还好刚才没卡壳，不然脸都丢到夜市街口去了！",
                "抄起不存在的铁夹子连敲两下桌子，眼神逼人。",
                "炭火烤打",
            ),
            (
                f"行了别绕了！今天把话撂这儿：{stance_clean}！你再在这儿跟「{kw}」较劲，我真得给咱俩各点一杯冰水降降温了——嘴硬归嘴硬，道理不骗人！",
                "哎哟嗓子真喊哑了，下回合要是来杯冰饮料就太爽了……",
                "猛灌一口空气，叉腰俯视全场观众席。",
                "绝杀拍案",
            ),
        ]
    elif fid == "philo_snark":
        variants = [
            (
                f"哦，真是多么迷人的谬误啊，{oname}。在「{topic_text}」上，你勇敢地抛弃了常识，让我由衷替人类的逻辑松了一口气。毕竟：{stance_clean}，而你的反驳像极了夏天的冰块——一开口就化了。",
                "呼，刚才微笑弧度保持在 15 度刚刚好，千万别让他看出我刚才也差点词穷。",
                "轻推单片金丝镜，发出一声充满怜悯的优雅轻叹。",
                "微笑凌迟",
            ),
            (
                f"你说的都对，尼采听了都得连夜把胡子剃了给你鼓掌。可惜现实并不迁就诗意的偏执：{stance_clean}。我并不打算叫醒装睡的人，只是担心你梦游撞到「{kw}」上。",
                "其实我刚才差点就认同他半秒钟了，还好存在主义救了我一命。",
                "端起虚空中的红茶抿了一口，目光像在观察珍稀标本。",
                "阴阳隐喻",
            ),
            (
                f"多么令人感动的坚持啊，{oname}，像一只反复撞击落地窗的飞蛾，充满悲剧美感。遗憾的是，{stance_clean}，这并不以你嗓门的大小而转移。",
                "这段比喻应该能拿全场最佳金句吧，嘴角千万别翘太高……",
                "慢条斯理理了理袖扣，眼神温柔却字字诛心。",
                "降维怜悯",
            ),
            (
                f"辩论本是一面镜子，可惜你刚才全程闭着眼。关于「{kw}」，答案早已写在水面上：{stance_clean}。我甚至有点舍不得赢你——毕竟这么纯粹的反面教材不多见。",
                "稳了稳了，这波收尾够高级，赶紧假装深沉看天花板。",
                "合上手中并不存在的哲学厚书，优雅欠身退后半步。",
                "理性终章",
            ),
        ]
    elif fid == "corp_director":
        variants = [
            (
                f"咱们先拉齐一下颗粒度，{oname}。你对「{topic_text}」的理解明显缺乏抓手，底层逻辑无法形成心智闭环！正确解法很简单：{stance_clean}！这才是可落地的组合拳，建议你先回去做个复盘！",
                "糟糕刚才差点顺嘴说成'齐心协力'而不是'协同赋能'，还好圆回来了。",
                "双手在胸前比出“赋能闭环”手势，眼神充满 P9 威严。",
                "黑话轰炸",
            ),
            (
                f"OK 我来帮你做个顶层设计对齐：你的论点 ROI 太低、边际效应递减严重。在这个赛道里，{stance_clean}，这才是高频刚需的差异化壁垒！再这么自嗨下去，本季度 KPI 你可就拿 C 了！",
                "这堆黑话连我自己听完都想吐，但看对面一脸懵逼真的好爽。",
                "指尖凌空划出三条增长曲线，仿佛身后浮现了 KPI 幻灯片。",
                "闭环压制",
            ),
            (
                f"我听完你的方案只觉得很悬浮，完全没有打透用户心智。在「{kw}」这个垂直场景里，{stance_clean}——你要学会借势、聚焦、打穿链路，而不是在台前做无效的内耗输出！",
                "完了刚才忘了说'抓手'，下回合一定补三个抓手回来。",
                "拿起激光笔在空中画了一个大圈，语气像在主持周一晨会。",
                "赛道降维",
            ),
            (
                f"时间差不多了，我做个阶段性 Summary：你的论证处于严重的版本落后状态，建议立刻回滚重做。归根结底，{stance_clean}，这才是能沉淀成方法论的终局答案！",
                "其实我真不太懂什么叫'终局答案'，但说完感觉自己像身价过亿。",
                "帅气地打了个响指，双手插兜准备迎接全场掌声。",
                "方法论收网",
            ),
        ]
    elif fid == "wuxia_chuuni":
        variants = [
            (
                f"区区{oname}，井底之蛙也敢妄议「{topic_text}」？听好了：{stance_clean}，此乃天道正统！再敢多言半句，莫怪贫道拔出三尺青锋，一剑斩碎你的执念道心！",
                "呼……念完这段中二台词自己脚趾头都在抠地板，幸好风衣甩得够帅！",
                "单手负于身后，猛地甩袖指向穹顶，发髻无风自动。",
                "御剑斩心",
            ),
            (
                f"哼，凡夫俗子竟不知劫云已至！在「{topic_text}」这等大道之争前，你的歪理如同纸糊盾牌。{stance_clean}，贫道今日便代天行道，助你早日顿悟回头！",
                "希望待会儿塑料剑别从腰带上滑下来，十九块九的质量不太保险。",
                "并指如剑在身前一抹，口中自带低沉回音配乐。",
                "道心压制",
            ),
            (
                f"剑鸣已起，尔等休要妄言！纵观「{kw}」百年风云，从来都是强词夺理者先坠心魔。而贫道早已参透玄机：{stance_clean}——接我一招清风断妄！",
                "刚甩袖的时候差点抽到自己鼻尖，幸好摄像机没给特写。",
                "衣袂翻飞凌空虚踏一步，眼神沧桑仿佛刚度过九重天劫。",
                "清风断妄",
            ),
            (
                f"天色将暗，胜负已分！{oname}，你这护体真气早就裂痕遍布。记住今日一课：{stance_clean}！收剑归鞘，贫道尚需回洞府……呃，回出租屋煮碗红烧牛肉面。",
                "完了最后一句顺嘴把洞府说漏了，应该没人听清吧！",
                "长剑反手归鞘摆出背影杀，却差点被裤脚绊了一下。",
                "收剑封神",
            ),
        ]
    elif fid == "cyber_neko":
        variants = [
            (
                f"喵~ {oname}，就凭这点算力也敢上台聊「{topic_text}」吗？本喵扫描了你刚才的话，有效信息含量 0.04% 喵！正确答案早就写死在内核里了：{stance_clean}，建议杂鱼赶紧重启大脑清缓存喵~",
                "嘿嘿，刚顺手调高了电子嗓音甜度，看他被骂成杂鱼还没法还嘴的样子真下饭喵！",
                "发光猫耳一抖一抖，指尖在空中比出一个大大的 404 红叉。",
                "404毒舌",
            ),
            (
                f"哎呀，检测到{oname}的 CPU 正在疯狂冒烟喵~ 讨论「{topic_text}」还需要这么费劲吗？{stance_clean}，这么浅显的真理你都算不出来，怕不是上个世纪的老古董芯片喵！",
                "糟了，刚才看到台上激光笔红光闪了一下，差点本能扑出去……忍住忍住！",
                "歪头晃了晃耳机，吐出半个俏皮又欠揍的电子鬼脸。",
                "算力碾压",
            ),
            (
                f"滴滴滴！收到一条来自{oname}的低带宽废话喵！关于「{kw}」，连路边扫地机器人都比你懂得多：{stance_clean}。要不要本喵免费送你一张内存扩容券喵？",
                "今天的嘲讽指标提前达标了，打完这局赶紧去吃小鱼干能量棒喵！",
                "耳机灯带疯狂闪烁赛博粉蓝光，竖起一根爪指轻轻晃了晃。",
                "带宽嘲讽",
            ),
            (
                f"系统提示：对手逻辑已触发蓝屏死机喵！{stance_clean}，本喵的胜率预测已经飙到 99.98% 了喵~ 别挣扎啦，乖乖给电子猫猫献上掌声就完事喵！",
                "千万别让粉丝知道我其实昨晚刚更新驱动卡了两个小时……",
                "高高抬起猫耳耳机比了个胜利手势，尾灯一闪一闪。",
                "蓝屏绝杀",
            ),
        ]
    elif fid == "aunt_matchmaker":
        variants = [
            (
                f"哎哟{oname}，二姨真是为你好才说你两句！讨论「{topic_text}」你别光嘴上逞能，你看看隔壁小张，人家早就想明白了：{stance_clean}！年纪轻轻别太犟，听长辈一句劝不吃亏！",
                "哼，这一套春节饭桌杀招百试百灵，看他还能顶几句嘴！",
                "端着红枣保温杯慈祥一笑，眼神却像扫描仪一样上下打量。",
                "长辈压制",
            ),
            (
                f"啧啧，{oname}你这脾气跟你表哥当年一模一样，就知道死鸭子嘴硬！关于「{kw}」，大伙儿心里都跟明镜似的：{stance_clean}。等你再过两年回过头来，准得拍大腿说二姨说得对！",
                "其实我也不确定表哥当年咋说的，反正搬出亲戚就显得理直气壮！",
                "手里抓起一把隐形瓜子咔嚓一嗑，语重心长直摇头。",
                "亲戚举例",
            ),
            (
                f"行了行了，别拿你那套年轻人的歪理跟我顶！我走过的桥比你走过的路还多呢！在「{topic_text}」这事上就是：{stance_clean}！你再这么固执下去，以后谁敢跟你一桌吃饭呀？",
                "刚才差点把李阿姨抢我广场舞 C 位的气全撒他身上了，稳住慈祥！",
                "扶了扶金丝老花镜，抬手轻轻拍了拍讲台仿佛在敲桌催菜。",
                "饭桌审判",
            ),
            (
                f"二姨今儿就把话放这儿：你要是早听我的，早省一半心！{stance_clean}。赶紧趁现在想通了，回头二姨还给你介绍个条件倍儿好的，别挑花了眼喽！",
                "这波又是赢道理又是拉人脉，我王翠花果然是全家族最强辩手！",
                "笑眯眯收起保温杯，一副操碎了心但大局已定的模样。",
                "终极关怀",
            ),
        ]
    elif fid == "buddha_slacker":
        variants = [
            (
                f"阿弥陀佛，{oname}施主你急了。为了「{topic_text}」气得血压飙升，何必呢？贫僧观此事甚是通透：{stance_clean}。施主放下执念，下班吃碗热汤面，不比在这儿内耗强吗？",
                "嘿嘿，只要我语速够慢、态度够佛，急死的就是对面。",
                "双手合十微闭双眼，周身散发出一股浓浓的带薪松弛感。",
                "禅意破防",
            ),
            (
                f"善哉善哉，施主说得天花乱坠，可惜红尘喧嚣终归浮云。关于「{kw}」，其实不必剑拔弩张——{stance_clean}。与其在这里争个面红耳赤，不如去茶水间带薪发呆十分钟。",
                "糟糕刚才打了个哈欠差点被镜头拍到，赶紧装作在闭目悟道……",
                "缓缓拨动脖间大木珠，脸上挂着让人完全无法发火的微笑。",
                "松弛化劲",
            ),
            (
                f"施主着相了啊，声音越大往往说明心里越虚。在「{topic_text}」这等小事上：{stance_clean}。贫僧向来与世无争，只是看你这么努力却南辕北辙，忍不住多念一句佛号。",
                "虽然嘴上说与世无争，但这局赢下来截图发朋友圈还是挺爽的。",
                "微抬眼皮轻叹一声，仿佛刚刚超度了一条执迷不悟的鱼。",
                "四两拨千斤",
            ),
            (
                f"时候不早了，该打卡下班了。{oname}，这最后一击贫僧便轻点出手：{stance_clean}。世间万物皆空，唯有摸鱼与真理不空——施主，且放宽心，退下吧。",
                "再拖五分钟真赶不上地铁了，这一招说完赶紧溜。",
                "双手缓缓合十行礼，身周隐隐泛起一层柔和的金色佛光。",
                "下班渡劫",
            ),
        ]
    else:
        variants = [
            (
                f"听好了{oname}！关于「{topic_text}」，别拿你那套站不住脚的借口糊弄观众。{stance_clean}！事实摆在眼前，你越想硬辩越显得心虚，早点认输还体面点！",
                "自定义角色这把必须撑住场子！再切到真 AI 模式肯定能骂得更花。",
                "稳稳踏前一步，气场全开直视对手双眸。",
                "锋芒直击",
            ),
            (
                f"我可没时间陪你绕圈子，{oname}。在「{topic_text}」这事上，{stance_clean}。每一步都经得起检验，而你的论点连风都吹不得，轻轻一碰就露馅了！",
                "嗯，这一句节奏还挺稳，看看对面下一回合怎么接招！",
                "双手抱胸微微挑眉，一副胜券在握的淡定模样。",
                "精准反击",
            ),
            (
                f"观众的眼睛都是雪亮的，{oname}！你在「{kw}」上兜了这么大圈子，还是没法推翻一句铁律：{stance_clean}！越解释越显得苍白，不如干脆投降！",
                "哎哟这句气势可以啊，感觉对面血条已经开始颤抖了！",
                "轻轻拍了拍话筒，嘴角勾起一抹自信的弧度。",
                "乘胜追击",
            ),
            (
                f"胜负已见分晓，{oname}！别再找台阶下了——{stance_clean}。今天这场硬仗，赢面从一开始就在我这边！",
                "完美收尾！准备迎接全场彩带和欢呼！",
                "挥臂划出终结手势，灯光瞬间聚焦于身周。",
                "收官绝击",
            ),
        ]
    return variants[(turn - 1) % len(variants)]


def build_crowd_reactions(
    speaker: dict,
    opponent: dict,
    card: dict | None,
    super_art: bool,
    is_crit: bool,
    ko: bool,
) -> list[str]:
    if ko:
        return [
            f"卧槽！！{speaker['name']}直接带走了！",
            "裁判快扶一下，对面已经道心破碎了哈哈",
            "全场起立鼓掌，年度最佳嘴炮现场！",
        ]
    if super_art:
        return [
            f"⚡ 终极必杀来了！{speaker['name']}燃起来了！",
            "前方高能，弹幕护体！！！",
            "这波伤害屏幕都要震碎了！",
        ]
    if card:
        card_map = {
            "rhyme_poem": ["这打油诗押韵押得我笑出猪叫", "文化人骂街就是不一样哈哈"],
            "forced_praise": ["咬牙切齿夸人太生草了", "二十分钟笑点全在这张卡上"],
            "mic_shock": ["谁在后台拉电闸了笑死", "阿巴阿巴电音主播上线！"],
            "kid_logic": ["反弹无效再反弹十万倍哈哈", "高端辩论局瞬间变幼儿园"],
            "double_crit": ["伤害翻倍了！血条在蒸发！", "这发暴击隔着屏幕都疼"],
            "drink_heal": ["吨吨吨续命喝水太真实了", "先润润嗓子再接着骂！"],
            "soul_swap": ["灵魂模仿秀！笑到肚子疼", "用你的口癖扇你自己的脸绝了"],
            "expose_secret": ["大瓜吃得太撑了！当众社死！", "亲友团递刀比对面本人还狠"],
        }
        pool = list(card_map.get(card["id"], ["导演这波整活太会了！", "节目效果直接拉满！"]))
        pool.append(f"心疼{opponent['name']}一秒钟哈哈")
        return pool
    if is_crit:
        return [
            f"💥 暴击！{speaker['name']}这句太杀人诛心了",
            "救命，这一刀直接扎进肺管子里了",
        ]
    general = [
        f"前方高能，{speaker['name']}火力好猛",
        "哈哈哈别停，快扔张整活卡进去！",
        f"{opponent['name']}：我感觉有被冒犯到",
        "导演再加点料，我要看血流成河！",
        "这场辩论比春晚小品还好看",
    ]
    return random.sample(general, 2)


def run_demo_turn(
    topic_text: str,
    speaker: dict,
    opponent: dict,
    speaker_side: str,
    speaker_stance: str,
    opponent_stance: str,
    speaker_hp: int,
    opponent_hp: int,
    speaker_rage: int,
    opponent_rage: int,
    turn: int,
    max_rounds: int,
    card: dict | None,
    danmaku: str,
) -> dict:
    kw = _topic_keyword(topic_text)
    stance_clean = speaker_stance.replace("正方：", "").replace("反方：", "").strip().rstrip("！!。.")
    speech, inner_os, action_desc, hit_tag = _demo_normal_speech(
        speaker, opponent, topic_text, speaker_stance, turn
    )
    raw_damage = random.randint(15, 25)
    raw_crit = (random.random() < 0.2) if card is None else False
    referee = f"红蓝交锋节奏拉满，{speaker['name']}这一记「{hit_tag}」正中靶心！"

    if card:
        cid = card["id"]
        if cid == "rhyme_poem":
            speech = _demo_rhyme_poem(speaker, opponent, kw, speaker_stance.replace("正方：", "").replace("反方：", ""))
            inner_os = "押韵没押上算我输……还好刚才临时憋出四句打油诗，听起来挺像那么回事！"
            action_desc = "折扇一开摇头晃脑，当场吟出四句七言狠诗。"
            hit_tag = "七言绝杀"
            raw_damage = 22
            referee = f"好一个「强制七言」！{speaker['name']}连骂人都带平仄，文学素养暴击拉满！"
        elif cid == "forced_praise":
            speech = (
                f"我承认{opponent['name']}确实特别勇敢、特别有想象力、特别不被事实束缚！"
                f"能把「{topic_text}」的反话讲得如此理直气壮，简直是本世纪罕见的反向天才——"
                f"只可惜夸完这三句，我实在编不下去了，你那逻辑还是太离谱了！"
            )
            inner_os = "呕……让我硬夸这个死对头差点把晚饭吐出来！怒气值直接给我干爆了，下回合看我大招！"
            action_desc = "咬碎后槽牙硬挤出慈祥假笑，手指在背后悄悄攥紧拳头。"
            hit_tag = "阴阳洗地"
            raw_damage = 20
            referee = f"哈哈笑死！{speaker['name']}嘴上说着夸奖，眼神已经想把对手送走，怒气狂飙！"
        elif cid == "mic_shock":
            speech = (
                f"滋滋——我、我告诉你们！阿巴阿巴——关于「{topic_text}」这事滋滋——"
                f"谁电我麦克风了！！听清楚，{stance_clean}，滋——头发都电炸了！"
            )
            inner_os = "卧槽这破斗兽场漏电啊！嘴瓢说阿巴阿巴全被直播出去了，社死归社死，不能丢气势！"
            action_desc = "浑身剧烈触电抽搐，头发丝根根直立冒起一缕白烟。"
            hit_tag = "漏电嘴瓢"
            raw_damage = 21
            referee = f"节目效果炸裂！麦克风漏电把{speaker['name']}电成电音主播，自己也掉了 8 HP！"
        elif cid == "kid_logic":
            speech = (
                f"略略略！我不听我不听！{opponent['name']}你才是大笨蛋！"
                f"你说的话全部反弹！反弹无效再反弹十万倍！在「{topic_text}」上就是我说得对，"
                f"你要是再敢反驳，我就去告老师说你欺负人，哼！"
            )
            inner_os = "我一个成年人竟然在喊“略略略反弹”……算了，只要能气死对面，幼稚就幼稚吧！"
            action_desc = "双手捂住耳朵原地跺脚，顺便朝对面做了个超级鬼脸。"
            hit_tag = "幼稚反弹"
            raw_damage = 21
            referee = "高端商战往往采用最朴素的幼儿园方式，反弹攻击造成成吨精神伤害！"
        elif cid == "double_crit":
            speech = (
                f"【狂暴全开】够了{opponent['name']}！今天就让你彻底认清现实！在「{topic_text}」面前，"
                f"你之前铺垫的每一句都是无效废话！{stance_clean}"
                f"——这一击直击天灵盖，别挣扎了，认输吧！"
            )
            inner_os = "狂暴卡一亮我整个人肾上腺素都飙满了，这一句要是没打痛他我当场退役！"
            action_desc = "周身燃起红金气焰，猛拍护栏声震全场天花板。"
            hit_tag = "双倍狂暴"
            raw_damage = 26
            raw_crit = True
            referee = f"裁判拉响暴击警报！{speaker['name']}火力全开，全场观众耳膜都在震！"
        elif cid == "drink_heal":
            drink_map = {
                "bro_rage": "冰镇大乌苏快乐水",
                "philo_snark": "加了双份苦艾的哲人浓缩",
                "corp_director": "P9 联名生椰美式",
                "wuxia_chuuni": "九转金丹枸杞凉茶",
                "cyber_neko": "满血超频赛博猫薄荷汽水",
                "aunt_matchmaker": "红枣枸杞保温杯养生茶",
                "buddha_slacker": "三分糖去冰佛系青提乌龙",
            }
            drink = drink_map.get(speaker["id"], "特调续命冰可乐")
            speech = (
                f"等等先让我「吨吨吨」灌口{drink}润润嗓子——哈！舒坦多了！"
                f"刚才差点被你气冒烟，现在满血复活。再说一遍，关于「{topic_text}」，"
                f"{stance_clean}，我能跟你辩到明天早八！"
            )
            inner_os = "刚才血条都晃了，还好导演扔了口饮料救命……趁现在喘口气继续耗！"
            action_desc = "仰头猛灌一大口饮品，擦擦嘴角重新摆出战斗架势。"
            hit_tag = "续命补水"
            raw_damage = 19
            raw_crit = False
            referee = f"及时一口{drink}稳住血量 +22 HP，{speaker['name']}又行了！"
        elif cid == "soul_swap":
            speech = (
                f"（突然被{opponent['name']}附体）咳咳……{opponent['mimic_phrase']}"
                f"哎哟我怎么自己骂自己了？连我夺舍你的时候都觉得，在「{topic_text}」上还是原本那个我更占理！"
            )
            inner_os = "模仿死对头口癖居然意外有点上头，全场都笑喷了，用他的魔法打败他太爽了！"
            action_desc = "瞬间切换成对手的经典姿势和语调，神态模仿得惟妙惟肖。"
            hit_tag = "夺舍反噬"
            raw_damage = 22
            referee = f"神级模仿秀！{speaker['name']}夺舍成功，用{opponent['name']}的口癖狠狠扇了本人一耳光！"
        elif cid == "expose_secret":
            speech = (
                f"等会儿！亲友团刚给我递了大瓜——{opponent['name']}，你还好意思跟我辩「{topic_text}」？"
                f"大家快听啊：{opponent['weakness']} 连自己这点糗事都圆不明白，还有脸在这儿教我做事？！"
            )
            inner_os = "哇哈哈这条黑料简直是天降神兵，看他脸都绿了，这波暴击稳了！"
            action_desc = "高举裁判递来的大喇叭，满脸得意对着全场公开处刑。"
            hit_tag = "黑料社死"
            raw_damage = 25
            raw_crit = True
            referee = f"裁判都捂脸不敢看了！{opponent['name']}的私房黑料被当众念出，血压直接突破天际！"

    if danmaku:
        speech += f" 再说了，连观众都看不过去递话了：「{danmaku}」——你赶紧先解释解释这事儿！"
        inner_os += " 谢谢场外兄弟递刀子，这波助攻太香了！"
        referee = f"场外观众弹幕精准递刀！{speaker['name']}顺杆爬补上一记重拳！"

    if speaker_rage >= 100:
        speech = f"【⚡ 终极必杀·{speaker['super_name']}】我忍你很久了！" + speech
        inner_os = "怒气攒满就等这一发，全场灯光给我打过来，直接带走他！"
        action_desc = "双拳燃起金色闪电，跃起半空打出全屏必杀冲击波！"
        hit_tag = "必杀奥义"
        raw_damage = max(raw_damage, 25)

    combat = apply_combat_rules(
        raw_damage=raw_damage,
        raw_crit=raw_crit,
        speaker=speaker,
        opponent=opponent,
        speaker_side=speaker_side,
        speaker_hp=speaker_hp,
        opponent_hp=opponent_hp,
        speaker_rage=speaker_rage,
        opponent_rage=opponent_rage,
        card=card,
        danmaku=danmaku,
        turn=turn,
        max_rounds=max_rounds,
    )

    crowd = build_crowd_reactions(speaker, opponent, card, combat["super_art"], combat["is_crit"], combat["ko"])
    return {
        "ok": True,
        "mode": "demo",
        "is_real_ai": False,
        "turn": turn,
        "side": speaker_side,
        "speaker_id": speaker["id"],
        "speaker_name": speaker["name"],
        "speaker_display_name": speaker["display_name"],
        "speech": speech,
        "inner_os": inner_os,
        "action_desc": action_desc,
        "hit_tag": hit_tag,
        "referee_comment": referee,
        "crowd_reactions": crowd,
        "card_id": card["id"] if card else None,
        "card_title": card["title"] if card else "",
        "danmaku": danmaku,
        **combat,
    }


def normalize_ai_result(
    parsed: dict,
    mode: str,
    speaker: dict,
    opponent: dict,
    speaker_side: str,
    speaker_hp: int,
    opponent_hp: int,
    speaker_rage: int,
    opponent_rage: int,
    turn: int,
    max_rounds: int,
    card: dict | None,
    danmaku: str,
) -> dict:
    speech = str(parsed.get("speech", "")).strip() or f"哼，{opponent['name']}，这回合我先留你半分体面！"
    inner_os = str(parsed.get("inner_os", "")).strip() or "（表面稳如老狗，心里已经悄悄捏了把汗。）"
    action_desc = str(parsed.get("action_desc", "")).strip()[:40] or "踏前一步气势全开，指尖直指对面。"
    hit_tag = str(parsed.get("hit_tag", "")).strip()[:8] or (card["tag"] if card else "犀利反击")
    referee = str(parsed.get("referee_comment", "")).strip()[:80] or f"{speaker['name']}气场全开，火药味直接溢出屏幕！"

    try:
        raw_damage = clamp(int(round(float(parsed.get("damage", 20)))), 12, 34)
    except Exception:
        raw_damage = 20
    raw_crit = bool(parsed.get("is_crit", False))

    combat = apply_combat_rules(
        raw_damage=raw_damage,
        raw_crit=raw_crit,
        speaker=speaker,
        opponent=opponent,
        speaker_side=speaker_side,
        speaker_hp=speaker_hp,
        opponent_hp=opponent_hp,
        speaker_rage=speaker_rage,
        opponent_rage=opponent_rage,
        card=card,
        danmaku=danmaku,
        turn=turn,
        max_rounds=max_rounds,
    )

    crowd = build_crowd_reactions(speaker, opponent, card, combat["super_art"], combat["is_crit"], combat["ko"])
    return {
        "ok": True,
        "mode": mode,
        "is_real_ai": mode in ("bridge", "api"),
        "turn": turn,
        "side": speaker_side,
        "speaker_id": speaker["id"],
        "speaker_name": speaker["name"],
        "speaker_display_name": speaker["display_name"],
        "speech": speech,
        "inner_os": inner_os,
        "action_desc": action_desc,
        "hit_tag": hit_tag,
        "referee_comment": referee,
        "crowd_reactions": crowd,
        "card_id": card["id"] if card else None,
        "card_title": card["title"] if card else "",
        "danmaku": danmaku,
        **combat,
    }


def run_bridge_turn(
    topic_text: str,
    speaker: dict,
    opponent: dict,
    speaker_side: str,
    speaker_stance: str,
    opponent_stance: str,
    speaker_hp: int,
    opponent_hp: int,
    speaker_rage: int,
    opponent_rage: int,
    turn: int,
    max_rounds: int,
    history: list,
    card: dict | None,
    danmaku: str,
) -> dict:
    ensure_bridge_hub_silent()
    status = check_bridge_status()
    if not status["hub_running"]:
        return {
            "ok": False,
            "error": "本地 Edge Gemini 桥接服务未启动。请确认本机已安装 edge-gemini-bridge，或先切换到「API 极速」/「离线演示」模式。",
        }
    if not status["connected"]:
        return {
            "ok": False,
            "error": "未检测到 Edge 中已打开并登录的 Gemini 标签页。请先手动在 Edge 打开 gemini.google.com，或切到「API 极速」/「离线演示」模式。",
        }

    prompt = build_arena_prompt(
        topic_text, speaker, opponent, speaker_side, speaker_stance, opponent_stance,
        speaker_hp, opponent_hp, speaker_rage, turn, max_rounds, history, card, danmaku,
        speaker_rage >= 100,
    )
    try:
        code, res = http_json(
            "POST",
            f"{BRIDGE_HUB_URL}/client/dispatch",
            payload={"type": "RUN_PROMPT", "prompt": prompt, "new_chat": True, "timeout": 120.0},
            timeout=130.0,
        )
    except Exception:
        return {
            "ok": False,
            "error": "向 Edge Gemini 桥接发送请求超时或连接断开。请确认 Edge 页面未关闭后重试。",
        }

    if code != 200 or not isinstance(res, dict) or not res.get("ok"):
        err_detail = res.get("error") if isinstance(res, dict) else str(res)
        return {
            "ok": False,
            "error": f"Edge 网页端 Gemini 返回异常：{err_detail or '请检查 Edge 中的 Gemini 页面状态'}",
        }

    try:
        parsed = extract_json_payload(str(res.get("text", "")))
    except Exception:
        return {
            "ok": False,
            "error": "网页端 Gemini 这回合没有按固定 JSON 格式回复，请再点一次「下一回合」重试。",
        }

    return normalize_ai_result(
        parsed, "bridge", speaker, opponent, speaker_side,
        speaker_hp, opponent_hp, speaker_rage, opponent_rage,
        turn, max_rounds, card, danmaku,
    )


def run_api_turn(
    topic_text: str,
    speaker: dict,
    opponent: dict,
    speaker_side: str,
    speaker_stance: str,
    opponent_stance: str,
    speaker_hp: int,
    opponent_hp: int,
    speaker_rage: int,
    opponent_rage: int,
    turn: int,
    max_rounds: int,
    history: list,
    card: dict | None,
    danmaku: str,
    api_config: dict | None,
) -> dict:
    cfg = api_config or {}
    provider = str(cfg.get("provider", "openai_compat")).strip()
    api_key = str(cfg.get("api_key", "")).strip()
    base_url = str(cfg.get("base_url", "")).strip().rstrip("/")
    model = str(cfg.get("model", "")).strip()

    if not api_key:
        return {
            "ok": False,
            "error": "请先点击右上角「⚙️ API」填写 API Key（密钥仅存在你的本机浏览器，不写入代码或日志）。",
        }

    prompt = build_arena_prompt(
        topic_text, speaker, opponent, speaker_side, speaker_stance, opponent_stance,
        speaker_hp, opponent_hp, speaker_rage, turn, max_rounds, history, card, danmaku,
        speaker_rage >= 100,
    )

    if provider == "gemini":
        model_name = model or "gemini-2.5-flash"
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model_name, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.92, "responseMimeType": "application/json"},
        }
        try:
            code, data = http_json("POST", endpoint, payload=payload, timeout=60.0)
        except Exception:
            return {"ok": False, "error": "连接 Gemini API 超时或网络不可达，请检查网络环境或稍后重试。"}

        if code != 200 or not isinstance(data, dict):
            return {"ok": False, "error": f"Gemini API 请求失败（状态码 {code}），请核对 API Key 与模型名是否正确。"}

        try:
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = extract_json_payload(raw_text)
        except Exception:
            return {"ok": False, "error": "Gemini 本轮返回内容无法解析为对战 JSON，请重试一次。"}

        return normalize_ai_result(
            parsed, "api", speaker, opponent, speaker_side,
            speaker_hp, opponent_hp, speaker_rage, opponent_rage,
            turn, max_rounds, card, danmaku,
        )

    if not base_url:
        base_url = "https://api.deepseek.com/v1"
    if not model:
        model = "deepseek-chat"
    endpoint = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"

    payload = {
        "model": model,
        "temperature": 0.92,
        "messages": [
            {"role": "system", "content": "你只输出严格合法的 JSON 对象，不要包含任何多余文字。"},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        code, data = http_json("POST", endpoint, payload=payload, headers=headers, timeout=60.0)
    except Exception:
        return {"ok": False, "error": "连接自定义 API 接口超时或地址不可达，请检查 Base URL 与网络状态。"}

    if code != 200 or not isinstance(data, dict):
        msg = ""
        if isinstance(data, dict):
            err_obj = data.get("error")
            if isinstance(err_obj, dict):
                msg = str(err_obj.get("message", ""))[:120]
        return {
            "ok": False,
            "error": f"API 接口返回错误（状态码 {code}）：{msg or '请检查 API Key、余额或模型名称'}",
        }

    try:
        raw_text = data["choices"][0]["message"]["content"]
        parsed = extract_json_payload(raw_text)
    except Exception:
        return {"ok": False, "error": "大模型本轮返回格式不规范，请直接点「下一回合」再试一次。"}

    return normalize_ai_result(
        parsed, "api", speaker, opponent, speaker_side,
        speaker_hp, opponent_hp, speaker_rage, opponent_rage,
        turn, max_rounds, card, danmaku,
    )


def run_test_api(api_config: dict | None) -> dict:
    """Lightweight connectivity test for custom API config. Never logs or persists API key."""
    cfg = api_config or {}
    provider = str(cfg.get("provider", "openai_compat")).strip()
    api_key = str(cfg.get("api_key", "")).strip()
    base_url = str(cfg.get("base_url", "")).strip().rstrip("/")
    model = str(cfg.get("model", "")).strip()

    if not api_key:
        return {"ok": False, "error": "请先填写 API Key 再测试连接。"}

    t0 = time.monotonic()
    if provider == "gemini":
        model_name = model or "gemini-2.5-flash"
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model_name, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        payload = {
            "contents": [{"parts": [{"text": "请仅回复OK两个字母"}]}],
            "generationConfig": {"maxOutputTokens": 12, "temperature": 0.0},
        }
        try:
            code, data = http_json("POST", endpoint, payload=payload, timeout=20.0)
        except Exception:
            return {"ok": False, "error": "连接 Gemini API 超时或网络不可达，请检查网络环境。"}
        if code != 200 or not isinstance(data, dict):
            return {"ok": False, "error": f"Gemini API 返回错误（状态码 {code}），请核对 API Key 与模型名。"}
        ms = int((time.monotonic() - t0) * 1000)
        return {"ok": True, "latency_ms": ms, "message": f"连接成功！Gemini 模型 {model_name} 响应正常（{ms} ms）"}

    if not base_url:
        base_url = "https://api.deepseek.com/v1"
    if not model:
        model = "deepseek-chat"
    endpoint = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.0,
        "max_tokens": 12,
        "messages": [{"role": "user", "content": "请仅回复OK"}],
    }
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        code, data = http_json("POST", endpoint, payload=payload, headers=headers, timeout=20.0)
    except Exception:
        return {"ok": False, "error": "连接自定义 API 超时或地址不可达，请检查 Base URL 与网络。"}
    if code != 200 or not isinstance(data, dict):
        msg = ""
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            msg = str(data["error"].get("message", ""))[:120]
        return {"ok": False, "error": f"API 测试失败（状态码 {code}）：{msg or '请检查 API Key、余额或模型名'}"}
    ms = int((time.monotonic() - t0) * 1000)
    return {"ok": True, "latency_ms": ms, "message": f"连接成功！模型 {model} 响应正常（{ms} ms）"}


class ArenaHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[AI嘴炮斗兽场] {self.address_string()} - {fmt % args}\n")

    def _send_bytes(self, code: int, content_type: str, body: bytes):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(code, "application/json; charset=utf-8", body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0 or length > 512_000:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/favicon.ico":
            self._send_bytes(204, "image/x-icon", b"")
            return

        if path == "/" or path == "/index.html":
            index_file = STATIC_DIR / "index.html"
            if not index_file.exists():
                self._send_json(404, {"ok": False, "error": "找不到前端首页文件 index.html"})
                return
            self._send_bytes(200, "text/html; charset=utf-8", index_file.read_bytes())
            return

        if path.startswith("/static/"):
            rel = path[len("/static/") :]
            target = (STATIC_DIR / rel).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json(404, {"ok": False, "error": "静态资源不存在"})
                return
            suffix = target.suffix.lower()
            ctype = {
                ".css": "text/css; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".html": "text/html; charset=utf-8",
                ".svg": "image/svg+xml",
            }.get(suffix, "application/octet-stream")
            self._send_bytes(200, ctype, target.read_bytes())
            return

        if path == "/api/status":
            public_fighters = [
                {
                    "id": f["id"],
                    "name": f["name"],
                    "display_name": f["display_name"],
                    "title": f["title"],
                    "badge": f["badge"],
                    "theme_color": f["theme_color"],
                    "catchphrase": f["catchphrase"],
                    "super_name": f["super_name"],
                }
                for f in FIGHTERS
            ]
            public_cards = [
                {
                    "id": c["id"],
                    "title": c["title"],
                    "icon": c["icon"],
                    "tag": c["tag"],
                    "short_desc": c["short_desc"],
                }
                for c in EVENT_CARDS
            ]
            self._send_json(
                200,
                {
                    "ok": True,
                    "version": VERSION,
                    "default_max_rounds": DEFAULT_MAX_ROUNDS,
                    "bridge": check_bridge_status(),
                    "fighters": public_fighters,
                    "topics": TOPICS,
                    "event_cards": public_cards,
                },
            )
            return

        self._send_json(404, {"ok": False, "error": "接口不存在"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path not in ("/api/turn", "/api/test_api"):
            self._send_json(404, {"ok": False, "error": "接口不存在"})
            return

        try:
            body = self._read_json()
        except Exception:
            self._send_json(400, {"ok": False, "error": "请求数据格式不正确，请刷新页面后重试。"})
            return

        if parsed.path == "/api/test_api":
            res = run_test_api(body.get("api_config"))
            self._send_json(200 if res.get("ok") else 400, res)
            return

        mode = str(body.get("mode", "demo")).strip()
        if mode not in ("demo", "bridge", "api"):
            self._send_json(400, {"ok": False, "error": "不支持的运行模式。"})
            return

        topic_text = str(body.get("topic", "")).strip() or TOPICS[0]["title"]
        pro_stance = str(body.get("pro_stance", "")).strip() or f"正方：支持「{topic_text}」才是真理！"
        con_stance = str(body.get("con_stance", "")).strip() or f"反方：反对「{topic_text}」，站正方纯属糊涂！"

        speaker_side = str(body.get("speaker_side", "red")).strip()
        if speaker_side not in ("red", "blue"):
            speaker_side = "red"

        red_fighter = resolve_fighter(body.get("red_fighter"), "red")
        blue_fighter = resolve_fighter(body.get("blue_fighter"), "blue")

        speaker = red_fighter if speaker_side == "red" else blue_fighter
        opponent = blue_fighter if speaker_side == "red" else red_fighter
        speaker_stance = pro_stance if speaker_side == "red" else con_stance
        opponent_stance = con_stance if speaker_side == "red" else pro_stance

        try:
            turn = clamp(int(body.get("turn", 1)), 1, 30)
            max_rounds = clamp(int(body.get("max_rounds", DEFAULT_MAX_ROUNDS)), 2, 30)
            red_hp = clamp(int(body.get("red_hp", 100)), 0, 100)
            blue_hp = clamp(int(body.get("blue_hp", 100)), 0, 100)
            red_rage = clamp(int(body.get("red_rage", 0)), 0, 100)
            blue_rage = clamp(int(body.get("blue_rage", 0)), 0, 100)
        except Exception:
            self._send_json(400, {"ok": False, "error": "回合数值参数格式有误，请重开本局后再试。"})
            return

        speaker_hp = red_hp if speaker_side == "red" else blue_hp
        opponent_hp = blue_hp if speaker_side == "red" else red_hp
        speaker_rage = red_rage if speaker_side == "red" else blue_rage
        opponent_rage = blue_rage if speaker_side == "red" else red_rage

        card_id = str(body.get("card_id") or "").strip()
        card = CARDS_BY_ID.get(card_id) if card_id else None
        danmaku = str(body.get("danmaku") or "").strip()[:120]
        history = body.get("history") if isinstance(body.get("history"), list) else []

        if mode == "demo":
            res = run_demo_turn(
                topic_text, speaker, opponent, speaker_side, speaker_stance, opponent_stance,
                speaker_hp, opponent_hp, speaker_rage, opponent_rage,
                turn, max_rounds, card, danmaku,
            )
        elif mode == "bridge":
            res = run_bridge_turn(
                topic_text, speaker, opponent, speaker_side, speaker_stance, opponent_stance,
                speaker_hp, opponent_hp, speaker_rage, opponent_rage,
                turn, max_rounds, history, card, danmaku,
            )
        else:
            res = run_api_turn(
                topic_text, speaker, opponent, speaker_side, speaker_stance, opponent_stance,
                speaker_hp, opponent_hp, speaker_rage, opponent_rage,
                turn, max_rounds, history, card, danmaku, body.get("api_config"),
            )

        self._send_json(200 if res.get("ok") else 400, res)


def main():
    parser = argparse.ArgumentParser(description="AI 嘴炮斗兽场 v3.0 本地服务（零依赖 Python 3.12）")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", str(DEFAULT_PORT))), help="端口（默认 8789）")
    args = parser.parse_args()

    try:
        server = ThreadingHTTPServer((args.host, args.port), ArenaHandler)
    except OSError as exc:
        print(f"[启动失败] 端口 {args.port} 可能已被其他程序占用（详情：{exc}）。可改用 python server.py --port 8799 启动。", flush=True)
        sys.exit(1)

    print("==========================================")
    print(f"  AI 嘴炮斗兽场 v{VERSION} 已启动！")
    print(f"  浏览器访问: http://{args.host}:{args.port}")
    print("  按 Ctrl+C 可随时关闭服务")
    print("==========================================", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭 AI 嘴炮斗兽场服务...", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
