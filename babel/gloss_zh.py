"""PROJECT BABEL — 英文词义 → 中文词义映射。

用途：导出中↔生成语双向词典时，为每个概念提供中文词义。
纯静态表 + 确定性组合规则（派生词复合词），无外部数据、无网络。
未收录的英文词义原样返回，保证任何 DSL/未来概念都不会崩溃。
"""
from __future__ import annotations

# 英文词义 -> 中文词义。覆盖全部内置概念种子、领域/上下位父概念、
# 功能助词以及反义/隐喻提示中可能成概念的词。
EN_ZH: dict[str, str] = {
    # 功能词 / 代词
    "i": "我", "you": "你", "he/she": "他/她", "we": "我们", "they": "他们",
    "this": "这", "that": "那", "who": "谁", "what": "什么", "where": "哪里",
    "when": "何时", "how": "如何", "why": "为何",
    "and": "和", "be": "是", "if": "如果", "not": "不", "q": "疑问助词",
    "rel": "关系词", "then": "那么",
    # 数量
    "one": "一", "two": "二", "three": "三", "four": "四", "five": "五",
    "six": "六", "seven": "七", "eight": "八", "nine": "九", "ten": "十",
    "many": "多", "few": "少", "some": "一些", "all": "全部", "none": "无",
    "other": "其他", "same": "相同", "half": "半",
    # 人 / 亲属
    "person": "人", "man": "男人", "woman": "女人", "child": "孩子",
    "baby": "婴儿", "boy": "男孩", "girl": "女孩", "elder": "长者",
    "ancestor": "祖先", "mother": "母亲", "father": "父亲", "son": "儿子",
    "daughter": "女儿", "husband": "丈夫", "wife": "妻子",
    "grandmother": "祖母", "grandfather": "祖父", "family": "家庭",
    "parent": "父母", "spouse": "配偶", "grandparent": "祖父母",
    # 身体
    "head": "头", "hair": "头发", "eye": "眼睛", "ear": "耳朵",
    "nose": "鼻子", "mouth": "嘴", "tooth": "牙齿", "tongue": "舌头",
    "hand": "手", "finger": "手指", "foot": "脚", "leg": "腿",
    "arm": "手臂", "belly": "腹部", "heart": "心", "blood": "血",
    "bone": "骨头", "skin": "皮肤", "flesh": "肉", "face": "脸",
    "body": "身体",
    # 动物
    "animal": "动物", "dog": "狗", "wolf": "狼", "fox": "狐狸",
    "bear": "熊", "deer": "鹿", "rabbit": "兔", "mouse": "鼠",
    "bird": "鸟", "eagle": "鹰", "fish": "鱼", "snake": "蛇",
    "insect": "虫", "horse": "马", "cow": "牛", "pig": "猪",
    "sheep": "羊", "goat": "山羊", "chicken": "鸡",
    # 植物
    "plant": "植物", "tree": "树", "forest": "森林", "leaf": "叶",
    "root": "根", "seed": "种子", "grain": "谷物", "wheat": "小麦",
    "rice": "稻", "grass": "草", "flower": "花", "fruit": "果",
    "berry": "浆果",
    # 食物
    "food": "食物", "meat": "肉", "bread": "面包", "milk": "奶",
    "honey": "蜜", "salt": "盐", "beer": "啤酒", "soup": "汤",
    "fat": "脂肪",
    # 自然
    "fire": "火", "water": "水", "earth": "土", "air": "空气",
    "wind": "风", "rain": "雨", "snow": "雪", "ice": "冰",
    "cloud": "云", "sun": "太阳", "moon": "月亮", "star": "星",
    "sky": "天空", "night": "夜", "day": "日", "dawn": "黎明",
    "dusk": "黄昏", "river": "河", "lake": "湖", "sea": "海",
    "mountain": "山", "stone": "石", "sand": "沙", "smoke": "烟",
    "ash": "灰", "metal": "金属", "gold": "金", "silver": "银",
    "iron": "铁", "nature": "自然",
    # 器物
    "house": "房屋", "door": "门", "road": "路", "bridge": "桥",
    "boat": "船", "tool": "工具", "pot": "罐", "basket": "篮",
    "cloth": "布", "clothing": "衣服", "drum": "鼓", "spear": "矛",
    "bow": "弓", "arrow": "箭", "shield": "盾", "medicine": "药",
    "poison": "毒", "money": "钱", "wheel": "轮", "rope": "绳",
    "artifact": "器物", "weapon": "武器",
    # 空间 / 方位
    "village": "村庄", "city": "城市", "country": "国家", "world": "世界",
    "path": "小径", "border": "边界", "market": "市场", "field": "田野",
    "side": "边", "middle": "中间", "top": "顶", "bottom": "底",
    "inside": "里面", "outside": "外面", "space": "空间",
    # 时间
    "year": "年", "season": "季节", "spring": "春", "summer": "夏",
    "autumn": "秋", "winter": "冬", "month": "月", "week": "周",
    "today": "今天", "yesterday": "昨天", "tomorrow": "明天",
    "morning": "早晨", "evening": "傍晚", "time": "时间",
    "always": "总是", "never": "从不",
    # 性质
    "big": "大", "small": "小", "long": "长", "short": "短",
    "wide": "宽", "narrow": "窄", "heavy": "重", "light": "轻",
    "fast": "快", "slow": "慢", "hot": "热", "cold": "冷",
    "warm": "暖", "cool": "凉", "dry": "干", "wet": "湿",
    "new": "新", "old": "旧", "good": "好", "bad": "坏",
    "beautiful": "美丽", "ugly": "丑", "sweet": "甜", "bitter": "苦",
    "sour": "酸", "salty": "咸", "sharp": "锋利", "dull": "钝",
    "smooth": "光滑", "rough": "粗糙", "clean": "干净", "dirty": "脏",
    "full": "满", "empty": "空", "straight": "直", "curved": "弯曲",
    "round": "圆", "black": "黑", "white": "白", "red": "红",
    "green": "绿", "yellow": "黄", "blue": "蓝", "gray": "灰",
    "color": "颜色", "quality": "性质",
    # 动作
    "do": "做", "make": "制作", "go": "去", "come": "来", "eat": "吃",
    "drink": "喝", "sleep": "睡", "wake": "醒", "see": "看见",
    "hear": "听见", "know": "知道", "think": "想", "speak": "说",
    "say": "讲", "give": "给", "take": "拿", "steal": "偷",
    "kill": "杀", "die": "死", "live": "活", "burn": "烧",
    "cook": "煮", "hunt": "狩猎", "sow": "播种", "build": "建造",
    "weave": "织", "carry": "携带", "wash": "洗", "sew": "缝",
    "fight": "战斗", "rule": "统治", "love": "爱", "fear": "害怕",
    "want": "想要", "can": "能", "must": "必须", "open": "打开",
    "close": "关闭", "break": "打破", "join": "连接", "divide": "分开",
    "gather": "聚集", "scatter": "散布", "push": "推", "pull": "拉",
    "lift": "举起", "drop": "放下", "hold": "握住", "tie": "捆",
    "cover": "覆盖", "hide": "藏", "seek": "寻找", "find": "找到",
    "lose": "失去", "choose": "选择", "refuse": "拒绝",
    "accept": "接受", "promise": "许诺", "betray": "背叛",
    "help": "帮助", "hinder": "阻碍", "teach": "教", "learn": "学",
    "ask": "问", "answer": "回答", "call": "呼唤", "send": "派遣",
    "wait": "等待", "follow": "跟随", "lead": "带领", "walk": "走",
    "run": "跑", "fly": "飞", "swim": "游", "stand": "站",
    "sit": "坐", "lie_down": "躺下", "fall": "落下", "rise": "升起",
    "enter": "进入", "leave": "离开", "arrive": "到达",
    # 状态
    "life": "生命", "death": "死亡", "grow": "生长", "become": "成为",
    "change": "改变", "remain": "保持", "born": "出生", "sick": "生病",
    "health": "健康", "wound": "伤口", "cure": "治愈", "laugh": "笑",
    "cry": "哭", "smile": "微笑", "tear": "眼泪", "breath": "呼吸",
    "angry": "愤怒", "joy": "喜悦", "sorrow": "悲伤", "afraid": "害怕",
    "tired": "疲倦", "hungry": "饥饿", "thirsty": "口渴",
    "state": "状态", "ill": "疾病",
    # 社会
    "king": "国王", "chief": "首领", "warrior": "战士", "slave": "奴隶",
    "friend": "朋友", "enemy": "敌人", "stranger": "陌生人",
    "guest": "客人", "work": "工作", "play": "玩耍", "dance": "跳舞",
    "song": "歌", "story": "故事", "law": "法律", "judge": "法官",
    "witness": "证人", "oath": "誓言", "crime": "罪行",
    "punishment": "惩罚", "sin": "罪孽", "shame": "羞耻",
    "honor": "荣誉", "mercy": "怜悯", "war": "战争", "peace": "和平",
    "alliance": "联盟", "debt": "债务", "gift": "礼物", "price": "价格",
    "power": "权力", "courage": "勇气", "truth": "真理", "lie": "谎言",
    "luck": "运气", "wisdom": "智慧", "knowledge": "知识", "art": "艺术",
    "social": "社会", "relation": "关系", "conflict": "冲突",
    "order": "秩序", "ruler": "统治者", "act": "行为", "action": "行动",
    "wrong": "错误", "feeling": "情感", "obligation": "义务",
    "transfer": "转移", "value": "价值", "ability": "能力",
    "skill": "技能", "fortune": "命运",
    # 认知
    "name": "名字", "word": "词", "language": "语言", "dream": "梦",
    "soul": "灵魂", "spirit": "精神", "god": "神", "ghost": "鬼",
    "mind": "心智", "memory": "记忆", "meaning": "意义",
    "reason": "理性", "cognition": "认知", "speech": "言语",
    "communicate": "交流", "express": "表达", "begin": "开始",
    "music": "音乐", "harm": "伤害", "injury": "损伤", "heal": "治愈",
    # 反义 / 隐喻提示中可能出现的概念
    "young": "年轻", "rich": "富有", "poor": "贫穷", "strong": "强壮",
    "weak": "虚弱", "brave": "勇敢", "coward": "懦夫", "hate": "恨",
    "buy": "买", "sell": "卖", "evil": "邪恶", "dark": "黑暗",
    "edge": "边缘", "center": "中心", "base": "基础", "origin": "起源",
    "branch": "分支", "idea": "观念", "fate": "命运",
    "anger": "愤怒", "difficult": "困难", "clever": "聪明",
    "danger": "危险", "cunning": "狡猾", "hard": "坚硬", "kin": "亲属",
    "self": "自我",
}

# 派生复合词的组合规则（与 DERIVATIONS 模板一一对应）。
_SUFFIX_RULES = (
    ("-er", "者"),        # AGENT：teach-er → 教者
    ("-place", "之地"),   # PLACE：come-place → 来之地
    ("-ing", "（动作）"),  # NOMINAL：follow-ing → 跟随（动作）
    ("-ness", "性"),      # ABSTRACT：beautiful-ness → 美丽性
)
_PREFIX_RULES = (
    ("cause-", "使"),     # CAUSATIVE：cause-die → 使死
    ("little-", "小"),    # DIMINUTIVE
    ("big-", "大"),       # AUGMENTATIVE
)


def zh_gloss(gloss: str) -> str:
    """英文词义 → 中文词义。先查表，再按派生模板递归组合，最后原样回退。"""
    g = (gloss or "").strip()
    if not g:
        return ""
    hit = EN_ZH.get(g)
    if hit is not None:
        return hit
    for suf, zh_suf in _SUFFIX_RULES:
        if g.endswith(suf) and len(g) > len(suf):
            return zh_gloss(g[: -len(suf)]) + zh_suf
    for pre, zh_pre in _PREFIX_RULES:
        if g.startswith(pre) and len(g) > len(pre):
            return zh_pre + zh_gloss(g[len(pre):])
    return g


def zh_sort_key(gloss: str) -> bytes:
    """中文排序键：优先按 GB2312 编码序（近似拼音序），生僻字回退 Unicode。"""
    try:
        return gloss.encode("gb2312")
    except UnicodeEncodeError:
        return gloss.encode("utf-8")
