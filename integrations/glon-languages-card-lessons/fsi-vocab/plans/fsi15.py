"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 15: asking the way on foot; in a department store (pp. 330-349).

Mr Wong asks a pedestrian how to get to the Wing On Company, then asks a clerk
where the sweater department is. The grammar is 由…點去…? 'how do you get to …
from …?', directional verbs 上/落/出/入 (+ 嚟/去), 先…然後… 'first…, then…',
two-part verbs (行到, 過咗, 讀到), 第 + number 'the …th', 頁 and 課 as measures,
樓上/樓下/地下, and 請 + verb 'please'.
Source sections: Basic Conversation, Notes 1-10, Drills 1-16, Say It in Cantonese.
"""
CHAPTER = 15
UNIT = {
    "mainUnitId": "main-1", "number": 15, "title": "FSI 15 — Which way, which floor?",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 15, "sourcePages": "330-349",
    "description": ("Vocabulary-first conversion of FSI Lesson 15: asking how to get somewhere on foot, first-then "
                    "directions, going up and down floors in a department store, and pages and lessons. Covers the "
                    "Basic Conversation, Notes, Drills 1-16 and Say It in Cantonese."),
}

WORDS = {
    "由": ("jau4", "from (a place)", "preposition"),
    "路人": ("lou6 jan4", "pedestrian; passer-by", "noun"),
    "落": ("lok6", "go down", "verb"),
    "落去": ("lok6 heoi3", "go down (there)", "verb"),
    "然後": ("jin4 hau6", "then; after that", "conjunction", "FSI yìhn(jī)hauh."),
    "街市": ("gaai1 si5", "food market", "noun"),
    "中環街市": ("zung1 waan4 gaai1 si5", "Central Market", "name"),
    "德輔道中": ("dak1 fu6 dou6 zung1", "Des Voeux Road Central", "name"),
    "問": ("man6", "ask", "verb",
          "The shared lexicon has 問 as maan6, which looks like an error for man6; this course uses man6. Tutor to confirm."),
    "人": ("jan4", "person; someone", "noun"),
    "再": ("zoi3", "again", "adverb"),
    "部": ("bou6", "department (in a store)", "noun", "FSI bouhfahn (部份); this course uses 部 alone. Tutor to confirm."),
    "上": ("soeng5", "go up", "verb"),
    "請": ("ceng2", "please (+ verb); invite", "verb"),
    "地下": ("dei6 haa2", "ground floor", "pronoun", "FSI deihhá."),
    "樓上": ("lau4 soeng6", "upstairs", "pronoun"),
    "樓下": ("lau4 haa6", "downstairs", "pronoun"),
    "上便": ("soeng6 bin6", "above; on top; upstairs", "pronoun"),
    "下便": ("haa6 bin6", "below; under; downstairs", "pronoun"),
    "出便": ("ceot1 bin6", "outside", "pronoun"),
    "讀": ("duk6", "read; study", "verb"),
    "頁": ("jip6", "page", "classifier"),
    "課": ("fo3", "lesson", "classifier"),
    "第": ("dai6", "ordinal prefix: the …th", "prefix"),
    "打開": ("daa2 hoi1", "open (a book)", "verb", "FSI dáhòi."),
    "上次": ("soeng6 ci3", "last time", "noun"),
    "換衫": ("wun6 saam1", "change clothes", "verb"),
    "叫車": ("giu3 ce1", "call for a cab", "verb"),
    "街口": ("gaai1 hau2", "intersection; street corner", "noun", "FSI gàaiháu."),
    "出去": ("ceot1 heoi3", "go out", "verb"),
    "上去": ("soeng5 heoi3", "go up (there)", "verb"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)
HOW = "點=w:點:how"


def sessions(c, Session):
    out = []

    # ---- Session 1: how do I get to Wing On? (BC 1-8; Notes 1, 8) ----------------------------------------
    s = Session(c, 15, 1, "How do I get to Wing On?",
                "Ask a passer-by how to get somewhere, and understand 'first go down…, then turn left'.",
                ["Ask 'could you tell me how to get to Wing On from here?'", "Say 'first go down to Queen's Road Central, then turn left'."],
                ["由 + place + 點去 + place 呀? 'how do you get from … to …?'", "…先, 然後… 'first…, then…'."])
    s.explain("FSI Lesson 15. Mr Wong asks a passer-by the way.", "Lesson fifteen. Mr Wong asks a passer by the way.")
    s.explain(*WORDS_FIRST)
    s.build(HOW + " 去 永安公司 呀 ？", "How do you get to the Wing On Company?")
    s.word("由", "It means from, a place.")
    s.build("請問 ， 由 呢度 " + HOW + " 去 永安公司 呀 ？", "Could you please tell me how to get to Wing On from here?")
    s.word("路人", "It means a pedestrian, or passer by.")
    s.word("落", "It means go down.")
    s.word("落去", "It means go down there.")
    s.build("行 落去 大道中 先 。", "First go down to Queen's Road Central.")
    s.word("然後", "It means then, after that.")
    s.build("行 落去 大道中 先 ， 然後 轉左 。", "First go down to Queen's Road Central, then turn left.")
    s.explain("…先, 然後… 'first …, then …': 先 goes at the end of the first part, 然後 starts the second. "
              "由 'from': 由呢度點去…? 'how do you get to … from here?'",
              "First goes at the end of the first part. Then starts the second.",
              "From here, how, go: how do you get there from here?")
    s.listen("請問 ， 由 呢度 " + HOW + " 去 永安公司 呀 ？", "Could you please tell me how to get to Wing On from here?")
    s.explain(*ROLE)
    s.say("You are Mr Wong. Ask the passer-by how to get to Wing On from here.",
          "請問 ， 由 呢度 " + HOW + " 去 永安公司 呀 ？", "Could you please tell me how to get to Wing On from here?")
    s.say("You are the passer-by. Say: first go down to Queen's Road Central, then turn left.",
          "行 落去 大道中 先 ， 然後 轉左 。", "First go down to Queen's Road Central, then turn left.")
    s.say("As Mr Wong, repeat: turn left.", "轉左 。", "Turn left.")
    s.character("由")
    s.character("落")
    out.append(s)

    # ---- Session 2: straight on to Central Market (BC 9-14; Notes 4-6) ----------------------------------
    s = Session(c, 15, 2, "Past the market",
                "Follow and give directions with 'go as far as', 'once past', and 'ask again there'.",
                ["Say 'go straight till you get to Central Market, and turn right'.", "Say 'when you get there, ask again'."],
                ["行到 'walk as far as'; 過咗 'once past'.", "去到 'when you get there'."])
    s.explain("The passer-by goes on.", "The passer by goes on.")
    s.explain(*WORDS_FIRST)
    s.word("街市", "It means a food market.")
    s.word("中環街市", "It is Central Market, in Hong Kong.")
    s.build("咁|gam2 ， 一直 行 到 中環街市 ， 轉右 。", "Then go straight till you get to Central Market, and turn right.")
    s.word("德輔道中", "It is Des Voeux Road Central, a street in Hong Kong.")
    s.build("過 咗 街市 ， 就 係 德輔道中 嘞 。", "When you get past the market, you are on Des Voeux Road Central.")
    s.word("問", "It means ask.")
    s.review("人")
    s.word("再", "It means again.")
    s.build("去 到 嗰度 ， 再 問 人 啦 。", "When you get there, ask again.")
    s.explain("Two-part verbs: the first part is the action, the second is the result. 行到 'walk, arrive: walk as far as', "
              "去到 'get to', 過咗 'get past'. 問人 'ask someone'.",
              "Two part verbs: the action, then the result. Walk, arrive: walk as far as.",
              "Go, arrive: get there. Pass, done: once you are past.")
    s.listen("去 到 嗰度 ， 再 問 人 啦 。", "When you get there, ask again.")
    s.explain(*ROLE)
    s.say("As the passer-by, say: go straight till you get to Central Market, and turn right.",
          "一直 行 到 中環街市 ， 轉右 。", "Go straight till you get to Central Market, and turn right.")
    s.say("Say: when you get past the market, you are on Des Voeux Road Central.",
          "過 咗 街市 ， 就 係 德輔道中 嘞 。", "When you get past the market, you are on Des Voeux Road Central.")
    s.say("Say: when you get there, ask again.", "去 到 嗰度 ， 再 問 人 啦 。", "When you get there, ask again.")
    s.character("問")
    s.character("街市")
    out.append(s)

    # ---- Session 3: the sweater department (BC 15-19; Note 10) ------------------------------------------
    s = Session(c, 15, 3, "The sweater department",
                "Ask where a department is in a store, and politely tell someone to go up.",
                ["Ask 'where is the sweater department?'", "Say 'please go up to the third floor'."],
                ["賣 + thing + 嗰個部 'the department that sells …'.", "請 + verb: please (polite)."])
    s.explain("At Wing On, Mr Wong asks a clerk.", "At Wing On, Mr Wong asks a clerk.")
    s.explain(*WORDS_FIRST)
    s.word("部", "It means a department, in a store.")
    s.build("賣 冷衫=w:冷衫:laang1-saam1 嗰 個 部 喺 邊度 呀 ？", "Where is the sweater department?")
    s.word("上", "It means go up.")
    s.build("上 三 樓|lau2", "go up to the third floor")
    s.word("請", "Before a verb it means please. On its own: invite.")
    s.build("請 上 三 樓|lau2 啦 。", "Please go up to the third floor.")
    s.explain("賣冷衫嗰個部 'the department that sells sweaters': the description comes first. 請 + verb is a polite 'please': "
              "請上三樓啦. Floors: 三樓 is the third floor, counting the ground floor as the first.",
              "Sell sweaters, that department: the description comes first.",
              "Please, before a verb, is polite: please go up to the third floor.")
    s.listen("請 上 三 樓|lau2 啦 。", "Please go up to the third floor.")
    s.explain(*ROLE)
    s.say("As Mr Wong, ask the clerk where the sweater department is.", "賣 冷衫=w:冷衫:laang1-saam1 嗰 個 部 喺 邊度 呀 ？",
          "Where is the sweater department?")
    s.say("You are the clerk. Say: please go up to the third floor.", "請 上 三 樓|lau2 啦 。", "Please go up to the third floor.")
    s.say("Ask where the shoe department is.", "賣 鞋 嗰 個 部 喺 邊度 呀 ？", "Where is the shoe department?")
    s.character("請")
    s.character("上")
    out.append(s)

    # ---- Session 4: upstairs, downstairs (Notes 2, 3; Drills 1, 2, 12, 13, 15, 16) -------------------------
    s = Session(c, 15, 4, "Upstairs and downstairs",
                "Say where someone is waiting, and say you are going up or down a floor.",
                ["Say 'he's waiting for you upstairs' and 'on the ground floor'.", "Say 'I'm on the second floor; now I'm going up to the third'."],
                ["樓上, 樓下, 地下; 上便, 下便, 出便, 入便.", "上 / 落 + floor; 上去 / 落去."])
    s.explain("Up and down, inside and outside.", "Up and down, inside and outside.")
    s.explain(*WORDS_FIRST)
    s.word("地下", "It means the ground floor.")
    s.word("樓上", "It means upstairs.")
    s.word("樓下", "It means downstairs.")
    s.word("上便", "It means above, or on top.")
    s.word("下便", "It means below, or under.")
    s.word("出便", "It means outside.")
    s.build("佢 喺 樓上 等 你 。", "He's waiting for you upstairs.")
    s.build("佢 喺 地下 等 你 。", "He's waiting for you on the ground floor.")
    s.build("佢 喺 出便 等 你 。", "He's waiting for you outside.")
    s.build("佢 喺 入便 等 你 。", "He's waiting for you inside.")
    s.build("我 喺 二 樓|lau2 ， 而家 上 三 樓|lau2 。", "I'm on the second floor; now I'm going up to the third.")
    s.build("我 喺 三 樓|lau2 ， 而家 落 二 樓|lau2 。", "I'm on the third floor; now I'm going down to the second.")
    s.build("我 由 地下 行 上 二 樓|lau2 。", "I walked from the ground floor up to the second floor.")
    s.word("上去", "It means go up there.")
    s.build("我 都 上去 。", "I'm going up too.")
    s.explain("上 'go up', 落 'go down', 出 'go out', 入 'go in' are verbs: they take a place, or 嚟 (towards me) or 去 (away). "
              "樓下 'downstairs' depends on where you are; 地下 is always the ground floor.",
              "Up, down, out and in are verbs. They take a place, or come or go after them.",
              "Downstairs depends on where you are. The ground floor is always the ground floor.")
    s.listen("佢 喺 樓上 等 你 。", "He's waiting for you upstairs.")
    s.explain(*ROLE)
    s.say("Ask the clerk which floor to go up to for shoes.", "買 鞋 上 幾 樓|lau2 呀 ？", "What floor do I go up to for shoes?")
    s.say("Say: go up to the fourth floor.", "上 四 樓|lau2 啦 。", "Go up to the fourth floor.")
    s.say("Ask which floor umbrellas are on.", "買 遮 喺 幾 樓|lau2 呀 ？", "What floor are umbrellas on?")
    s.say("Say: on the ground floor.", "喺 地下 。", "On the ground floor.")
    s.say("Say your father is waiting for him upstairs.", "你 爸爸 喺 樓上 等 你 。", "Your father is waiting for you upstairs.")
    s.character("樓上")
    s.character("地下")
    out.append(s)

    # ---- Session 5: page forty, lesson three (Notes 7, 9; Drills 3, 4) -----------------------------------
    s = Session(c, 15, 5, "Page forty, lesson three",
                "Talk about pages and lessons in class, and use 'the first, the second…'.",
                ["Ask 'what page did we get to last time?'", "Say 'open your books to page ten'."],
                ["第 + number = the …th: 第三課 'lesson three'.", "頁 'page' and 課 'lesson' take a number directly."])
    s.explain("In the classroom: pages and lessons.", "In the classroom: pages and lessons.")
    s.explain(*WORDS_FIRST)
    s.word("讀", "It means read, or study.")
    s.word("頁", "It means a page.")
    s.word("課", "It means a lesson.")
    s.word("第", "Before a number, it makes it: the first, the second, the third.")
    s.word("上次", "It means last time.")
    s.build("我哋 上次 讀 到 第 幾 頁 呀 ？", "What page did we get to last time?")
    s.build("讀 到 第 四 十 三 頁 。", "We got to page 43.")
    s.build("我哋 上次 讀 第 幾 課 呀 ？", "What lesson did we do last time?")
    s.build("第 三 課 。", "We did lesson 3.")
    s.word("打開", "It means open, a book.")
    s.build("打開 本 書 第 十 頁 。", "Open your book to page 10.")
    s.build("第 二 架 車", "the second car")
    s.build("第 二 條 街", "the next street")
    s.explain("第 + number + measure: the …th: 第三課 'the third lesson'. Floors don't take 第: 三樓 'the third floor'. "
              "頁 and 課 go straight after a number: 四十頁 'forty pages'; 第四十頁 'page forty'.",
              "Before a number and measure word: the third lesson. Floors do not take it.",
              "Forty pages, versus the fortieth page.")
    s.listen("我哋 上次 讀 到 第 幾 頁 呀 ？", "What page did we get to last time?")
    s.explain(*ROLE)
    s.say("Ask what lesson you did last time.", "我哋 上次 讀 第 幾 課 呀 ？", "What lesson did we do last time?")
    s.say("Say lesson fourteen.", "第 十 四 課 。", "Lesson 14.")
    s.say("Ask what page you read to last time.", "上次 讀 到 第 幾 頁 呀 ？", "What page did we read to last time?")
    s.say("Say page three hundred.", "第 三 百 頁 。", "Page 300.")
    s.character("讀")
    s.character("第")
    out.append(s)

    # ---- Session 6: first…, then… (Notes 1, 4, 8; Drills 6-11, 14) ----------------------------------------
    s = Session(c, 15, 6, "First this, then that",
                "Say what you'll do first and next, and give directions by intersections.",
                ["Say 'I'll go shopping first, and after that go to school'.", "Say 'when you've passed the third intersection, turn left'."],
                ["…先, 然後…", "過咗第三個街口, 就轉左."])
    s.explain("First this, then that.", "First this, then that.")
    s.explain(*WORDS_FIRST)
    s.build("唔該 你 去 中環 先 ， 然後 去 九龍 。", "Please go to Central first, and after that go to Kowloon.")
    s.build("我 想 去 買嘢 先 ， 然後 返學 。", "I think I'll go shopping first, and after that go to school.")
    s.word("換衫", "It means change clothes.")
    s.word("叫車", "It means call for a cab.")
    s.build("我 想 換衫 先 ， 然後 打電話 叫車 。", "I'll change clothes first, and then call for a cab.")
    s.word("街口", "It means an intersection, or street corner.")
    s.build("過 三 個 街口 ， 就 到 嘞 。", "Pass three intersections, and there it is.")
    s.build("過 咗 第 三 個 街口 ， 就 轉左 。", "When you've passed the third intersection, turn left.")
    s.build("由 呢度 " + HOW + " 去 天星碼頭 呀 ？", "How do you get to the Star Ferry from here?")
    s.word("出去", "It means go out.")
    s.build("我 而家 出去 德輔道中 等 你 。", "Now I'm going out to Des Voeux Road Central to wait for you.")
    s.build("唔 好 由 呢度 出去 。", "Don't go out this way.")
    s.listen("過 咗 第 三 個 街口 ， 就 轉左 。", "When you've passed the third intersection, turn left.")
    s.explain(*ROLE)
    s.say("Say you'll have a cup of tea first, and then go to work.", "我 想 飲 杯 茶 先 ， 然後 返工 。",
          "I'll have a cup of tea first, and then go to work.")
    s.say("Ask how to get to Central Market from here.", "由 呢度 " + HOW + " 去 中環街市 呀 ？",
          "How do you get to Central Market from here?")
    s.say("Say: after you pass the Mandarin Hotel, turn right.", "過 咗 文華酒店 ， 就 轉右 。",
          "After you pass the Mandarin Hotel, turn right.")
    s.character("街口")
    out.append(s)

    # ---- Session 7: Say It in Cantonese --------------------------------------------------------------------
    s = Session(c, 15, 7, "Around town and in the store",
                "Ask the way, give step-by-step directions, and find things in a department store.",
                ["Ask and give directions with first…then and intersections.", "Ask which floor sells what."],
                ["由…點去…?", "上 / 落 + floor; 樓上, 樓下, 出便."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the classmate sitting next to you.",
              "Say it in Cantonese. You speak to the classmate sitting next to you, and they respond.")
    s.say("Ask where you read to last time.", "我哋 上次 讀 到 邊度 呀 ？", "Where did we read to last time?")
    s.say("They say page three hundred.", "讀 到 第 三 百 頁 。", "We read to page 300.")
    s.say("Ask how to get to the Mandarin Hotel.", "請問 ， " + HOW + " 去 文華酒店 呀 ？",
          "Could you please tell me how to get to the Mandarin Hotel?")
    s.say("They say: go straight, and when you get to the third intersection, turn left.",
          "一直 行 ， 到 咗 第 三 個 街口 ， 轉左 。", "Go straight, and when you get to the third intersection, turn left.")
    s.say("In a department store, ask where the umbrella department is.", "賣 遮 嗰 個 部 喺 邊度 呀 ？",
          "Where is the umbrella department?")
    s.say("They say: on the ground floor.", "喺 地下 。", "On the ground floor.")
    s.say("Say you're going down to the ground floor to buy a raincoat: you'll wait for them there, OK?",
          "我 落 地下 買 雨褸 ， 我 喺 嗰度 等 你 ， 好 嗎 ？",
          "I'm going down to the ground floor to buy a raincoat. I'll wait for you there, OK?")
    s.say("They say: wait just a moment, and I'll go with you.", "等陣 ， 我 同 你 去 。", "Wait just a sec, and I'll go with you.")
    s.say("Ask what is for sale on the fourth floor.", "四 樓|lau2 有 啲 咩嘢 賣 呀 ？", "What's for sale on the fourth floor?")
    s.say("Say: go up to the third floor first, then go down to the first floor.",
          "上 三 樓|lau2 先 ， 然後 落 一 樓|lau2 。", "Go up to the third floor first, then go down to the first floor.")
    s.say("Say his boyfriend is outside waiting for her.", "你 男朋友 喺 出便 等 你 。", "Your boyfriend is outside waiting for you.")
    s.say("She says: please ask him to come in.", "唔該 你 叫 佢 入 嚟 啦 。", "Please ask him to come in.")
    s.character("出便")
    out.append(s)
    return out
