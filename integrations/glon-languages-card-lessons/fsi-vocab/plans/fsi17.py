"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 17: dates, trips and addresses (Vol. 2 pp. 23-42).

Two acquaintances, one Chinese and one American, meet at a party: going back to
America next week, a trip in 1967, relatives, an address, where you were born.
The grammar is dates and times in descending order (出年二月三號), days of the
week (禮拜 + number), months (number + 月), years (一九六七年; 舊年/今年/出年),
the question words 禮拜幾? 幾號? 幾月? 邊年?, time span after the verb, 打算
'plan to', 聽講 'I hear', 即係 'that is', 話唔定 'not sure', 至緊要 'be sure
to', and 嘅 to focus a past time (佢舊年嚟嘅).
Source sections: Basic Conversation, Notes A1-2 and B1-4, Drills 1-16, Say It in Cantonese.
"""
CHAPTER = 17
UNIT = {
    "mainUnitId": "main-1", "number": 17, "title": "FSI 17 — Dates and trips",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 17, "sourcePages": "23-42",
    "description": ("Vocabulary-first conversion of FSI Lesson 17: days of the week, months, years and dates, "
                    "talking about trips and plans, relatives and addresses. Covers the Basic Conversation, "
                    "Notes, Drills 1-16 and Say It in Cantonese."),
}

WORDS = {
    "好耐冇見": ("hou2 noi6 mou5 gin3", "long time no see", "phrase"),
    "返去": ("faan1 heoi3", "go back; return (there)", "verb"),
    "禮拜": ("lai5 baai3", "week; (alone) Sunday", "noun"),
    "下個": ("haa6 go3", "next (week, month)", "determiner"),
    "上個": ("soeng6 go3", "last; previous (week, month)", "determiner"),
    "聽講": ("teng1 gong2", "I hear (that…); I'm told", "verb", "FSI tèngginwah (聽見話)."),
    "號": ("hou6", "day of the month", "noun"),
    "打算": ("daa2 syun3", "plan to; intend to", "verb"),
    "即係": ("zik1 hai6", "that is; in other words", "phrase"),
    "話唔定": ("waa6 m4 ding6", "can't say for sure; maybe", "phrase"),
    "出年": ("ceot1 nin2", "next year", "noun", "FSI chēutnín: rising tone on 年 in this word."),
    "月": ("jyut6", "month", "noun"),
    "年": ("nin4", "year (in a date)", "noun"),
    "地方": ("dei6 fong1", "place", "noun"),
    "三藩市": ("saam1 faan4 si5", "San Francisco", "name"),
    "華盛頓": ("waa4 sing6 deon6", "Washington", "name"),
    "笪": ("daat3", "measure word for places", "classifier"),
    "親戚": ("can1 cik1", "relative(s)", "noun"),
    "下次": ("haa6 ci3", "next time", "noun"),
    "地址": ("dei6 zi2", "address", "noun"),
    "至緊要": ("zi3 gan2 jiu3", "be sure to; by all means", "phrase", "FSI jigányiu."),
    "出世": ("ceot1 sai3", "be born", "verb"),
    "日": ("jat6", "day; (after week) Sunday", "noun"),
    "星期": ("sing1 kei4", "week (another word for 禮拜)", "noun"),
    "幾": ("gei2", "which? how many? (in dates)", "pronoun"),
    "舊年": ("gau6 nin2", "last year", "noun"),
    "今年": ("gam1 nin2", "this year", "noun"),
    "嘅": ("ge3", "particle: that's how it was (focus on a past time)", "particle"),
    "至": ("zi3", "until; to (a time)", "preposition", "FSI ji 'until'."),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: going back next week (BC 1-6; Note B1) ---------------------------------------------------
    s = Session(c, 17, 1, "Going back next week",
                "Greet someone you haven't seen for a while, pass on what you've heard, and give a date.",
                ["Say 'long time no see' and 'I hear you're going back to America next week'.",
                 "Say 'I plan to go back on the 26th: that is, Thursday'."],
                ["聽講… 'I hear…'; 打算 + verb 'plan to'.", "Dates: number + 號; 即係 'that is'."])
    s.explain("FSI Lesson 17. Two acquaintances, one Chinese and one American, meet at a party.",
              "Lesson seventeen. Two acquaintances, one Chinese and one American, meet at a party.")
    s.explain(*WORDS_FIRST)
    s.word("好耐冇見", "It means: long time no see.")
    s.build("黃 先生 ！ 好耐冇見 噃 。", "Mr Wong! I haven't seen you in a long time.")
    s.word("返去", "It means go back there.")
    s.word("禮拜", "It means a week.")
    s.word("下個", "Before week or month, it means next.")
    s.word("聽講", "It means: I hear that.")
    s.build("聽講 你 下個 禮拜 返去 美國 ， 係 唔 係 呀 ？", "I hear you're going back to the States next week: is that right?")
    s.build("冇錯 。", "That's right.")
    s.review("號")
    s.word("打算", "It means plan to.")
    s.word("即係", "It means: that is, in other words.")
    s.build("我 打算 二 十 六 號 返去 ， 即係 禮拜 四 。", "I plan to go back on the 26th: Thursday, that is.")
    s.build("我 都 打算 去 美國 。", "I plan to go to America, too.")
    s.build("係 咩 ？ 你 幾時 去 呢|ne1 ？", "Is that so? When are you going?")
    s.explain("聽講 'I hear' starts a sentence passing on news. Days of the month are number + 號: 二十六號 'the 26th'. "
              "Days of the week are 禮拜 + number: 禮拜四 'Thursday'.",
              "I hear starts a sentence that passes on news.",
              "Days of the month are a number and the word for number. Days of the week are week and a number: week four is Thursday.")
    s.listen("聽講 你 下個 禮拜 返去 美國 ， 係 唔 係 呀 ？", "I hear you're going back to the States next week: is that right?")
    s.explain(*ROLE)
    s.say("You are the Chinese guest. Greet Mr Wong: long time no see.", "黃 先生 ！ 好耐冇見 噃 。",
          "Mr Wong! I haven't seen you in a long time.")
    s.say("Say you hear he's going back to the States next week: is that right?",
          "聽講 你 下個 禮拜 返去 美國 ， 係 唔 係 呀 ？", "I hear you're going back to the States next week: is that right?")
    s.say("You are the American. Say that's right: you plan to go back on the 26th, Thursday.",
          "冇錯 。 我 打算 二 十 六 號 返去 ， 即係 禮拜 四 。", "That's right. I plan to go back on the 26th: Thursday, that is.")
    s.say("As the Chinese guest, say you plan to go to America too.", "我 都 打算 去 美國 。", "I plan to go to America, too.")
    s.say("As the American, ask: is that so? When are you going?", "係 咩 ？ 你 幾時 去 呢|ne1 ？", "Is that so? When are you going?")
    s.character("禮拜")
    s.character("打算")
    out.append(s)

    # ---- Session 2: maybe next February (BC 7-14; Note B4) ---------------------------------------------------
    s = Session(c, 17, 2, "Maybe next February",
                "Say you're not sure when, say when you went somewhere, and say where you have relatives.",
                ["Say 'I'm not sure: maybe February next year'.", "Say 'I went in 1967, to San Francisco and Washington'."],
                ["Year + month + day: 出年二月.", "笪 for places: 嗰兩笪地方 'those two places'."])
    s.explain("When will he go?", "When will he go?")
    s.explain(*WORDS_FIRST)
    s.word("話唔定", "It means: I can't say for sure.")
    s.word("出年", "It means next year.")
    s.word("月", "It means a month. After a number: the month, January to December.")
    s.build("話唔定 㗎 。", "I'm not sure.")
    s.build("或者 出年 二 月 啦 。", "Maybe February next year.")
    s.build("你 有 冇 去 過 美國 呀 ？", "Have you ever been to the States before?")
    s.word("年", "After the digits of a year, it means year.")
    s.build("有 ， 一 九 六 七 年 去 過 。", "Yes, I made a trip in 1967.")
    s.word("地方", "It means a place.")
    s.build("去 過 邊 啲 地方 呀 ？", "What places did you go?")
    s.word("三藩市", "It means San Francisco.")
    s.word("華盛頓", "It means Washington.")
    s.build("去 過 三藩市 同 華盛頓 啫 。", "I went to San Francisco and Washington, that's all.")
    s.word("笪", "It is the measure word for places.")
    s.word("親戚", "It means relatives.")
    s.build("嗰 兩 笪 地方 我 都 有 親戚 喺度 。", "In those two places I have relatives.")
    s.explain("Dates go from the largest unit to the smallest: 出年二月三號 'next year, February, the 3rd'. Months are number + 月: "
              "二月 'February'. Years are read digit by digit: 一九六七年. 啦 at the end makes a time sound approximate.",
              "Dates go from the largest unit to the smallest: next year, February, the third.",
              "Months are a number and the word for month. Years are read digit by digit.")
    s.listen("或者 出年 二 月 啦 。", "Maybe February next year.")
    s.explain(*ROLE)
    s.say("As the Chinese guest, say you're not sure: maybe February next year.", "話唔定 㗎 。 或者 出年 二 月 啦 。",
          "I'm not sure. Maybe February next year.")
    s.say("As the American, ask if he has ever been to the States.", "你 有 冇 去 過 美國 呀 ？", "Have you ever been to the States before?")
    s.say("As the Chinese guest, say yes, in 1967.", "有 ， 一 九 六 七 年 去 過 。", "Yes, I made a trip in 1967.")
    s.say("As the American, ask what places he went.", "去 過 邊 啲 地方 呀 ？", "What places did you go?")
    s.say("Say San Francisco and Washington: you have relatives in both.",
          "去 過 三藩市 同 華盛頓 啫 。 嗰 兩 笪 地方 我 都 有 親戚 喺度 。",
          "San Francisco and Washington, that's all. In those two places I have relatives.")
    s.character("月")
    s.character("年")
    out.append(s)

    # ---- Session 3: be sure to come and see me (BC 15-20; Culture note 2) ------------------------------------
    s = Session(c, 17, 3, "Be sure to come and see me",
                "Offer your address, invite someone to visit, and say where you were born.",
                ["Say 'let me write my address for you; be sure to come and see me'.", "Say 'yes, I was born there'."],
                ["至緊要 + verb 'be sure to'.", "嚟 + place + 坐 'come and visit'."])
    s.explain("The American invites his new friend.", "The American invites his new friend.")
    s.explain(*WORDS_FIRST)
    s.word("下次", "It means next time.")
    s.build("你 下次 係 唔 係 都係 去 華盛頓 呀 ？", "Will you go to Washington next time, too?")
    s.build("係 呀 。", "That's right.")
    s.word("地址", "It means an address.")
    s.review("寫")
    s.build("等 我 寫 我 個 地址 畀 你 啦 。", "Let me write my address for you.")
    s.word("至緊要", "Before a verb it means: be sure to.")
    s.review("坐")
    s.build("到 咗 華盛頓 ， 至緊要 嚟 我哋 度 坐 吓 啊 。", "When you get to Washington, be sure to come and see me.")
    s.build("呀 ， 我 都 唔知 你 屋企 喺 華盛頓 添 。", "Oh, I didn't know your home was in Washington.")
    s.word("出世", "It means be born.")
    s.build("係 呀 。 我 喺 嗰度 出世 嘅 。", "Yes, I was born there.")
    s.explain("Traditionally a Chinese person says they come from their ancestral village, which may not be where they were born. "
              "嚟我哋度坐吓 'come and sit at our place' is the ordinary invitation to visit.",
              "Traditionally, a Chinese person says they come from their ancestral village, which may not be where they were born.",
              "Come and sit at our place is the ordinary invitation to visit.")
    s.listen("等 我 寫 我 個 地址 畀 你 啦 。", "Let me write my address for you.")
    s.explain(*ROLE)
    s.say("As the American, ask if he will go to Washington next time too.", "你 下次 係 唔 係 都係 去 華盛頓 呀 ？",
          "Will you go to Washington next time, too?")
    s.say("Say: let me write my address for you. Be sure to come and see me.",
          "等 我 寫 我 個 地址 畀 你 啦 。 到 咗 華盛頓 ， 至緊要 嚟 我哋 度 坐 吓 啊 。",
          "Let me write my address for you. When you get to Washington, be sure to come and see me.")
    s.say("As the Chinese guest, say you didn't know his home was in Washington.",
          "呀 ， 我 都 唔知 你 屋企 喺 華盛頓 添 。", "Oh, I didn't know your home was in Washington.")
    s.say("As the American, say yes, you were born there.", "係 呀 。 我 喺 嗰度 出世 嘅 。", "Yes, I was born there.")
    s.character("地址")
    s.character("寫")
    out.append(s)

    # ---- Session 4: days of the week (Note B2a; Drills 2, 4) --------------------------------------------------
    s = Session(c, 17, 4, "Monday to Sunday",
                "Say the days of the week and ask what day it is.",
                ["Say 'today is Thursday; tomorrow is Friday'.", "Ask 'what day of the week is tomorrow?'"],
                ["禮拜 + 一 to 六: Monday to Saturday; 禮拜日 or 禮拜: Sunday.", "禮拜幾? 'what day of the week?'"])
    s.explain("The days of the week are numbered from Monday.", "The days of the week are numbered from Monday.")
    s.explain(*WORDS_FIRST)
    s.build("禮拜 一", "Monday")
    s.build("禮拜 二", "Tuesday")
    s.build("禮拜 三", "Wednesday")
    s.build("禮拜 四", "Thursday")
    s.build("禮拜 五", "Friday")
    s.build("禮拜 六", "Saturday")
    s.word("日", "It means a day. After week, it means Sunday.")
    s.build("禮拜 日", "Sunday")
    s.word("幾", "In a date it means which.")
    s.build("聽日 禮拜 幾 呀 ？", "What day of the week is tomorrow?")
    s.build("今日 禮拜 四 。 聽日 禮拜 五 。", "Today is Thursday. Tomorrow is Friday.")
    s.build("我 禮拜 一 去 睇戲 。", "I'm going to a movie on Monday.")
    s.word("至", "Between two times it means until.")
    s.build("禮拜 四 至 禮拜 六", "Thursday to Saturday")
    s.build("聽日 禮拜 。", "Tomorrow is Sunday.")
    s.word("星期", "It means a week, like the word you learned before.")
    s.explain("禮拜 alone often means Sunday as well as 'week': 聽日禮拜 'tomorrow is Sunday'. 星期 'week' can replace 禮拜 "
              "everywhere except in meaning Sunday: 星期四 'Thursday'.",
              "Week, on its own, often means Sunday too.",
              "The other word for week works the same way, but it never means Sunday.")
    s.listen("聽日 禮拜 幾 呀 ？", "What day of the week is tomorrow?")
    s.explain(*ROLE)
    s.say("Today is Tuesday. Ask what day tomorrow is.", "聽日 禮拜 幾 呀 ？", "What day of the week is tomorrow?")
    s.say("Say tomorrow is Wednesday.", "聽日 禮拜 三 。", "Tomorrow is Wednesday.")
    s.say("Say you're going to a movie on Saturday.", "我 禮拜 六 去 睇戲 。", "I'm going to a movie on Saturday.")
    s.say("Say he works from Thursday until Saturday.", "佢 禮拜 四 至 禮拜 六 要 返工 。",
          "He has to go to work from Thursday until Saturday.")
    s.character("日")
    out.append(s)

    # ---- Session 5: months and dates (Notes B2b-d; Drills 3, 5, 6) ---------------------------------------------
    s = Session(c, 17, 5, "What date is it?",
                "Say months and dates, and ask what date, month or year something happened.",
                ["Ask 'what day of the month is Tuesday?' and answer.", "Say 'I came on July 2nd' and ask 'what year was he born?'"],
                ["Month: number + 月; 幾月? 'which month?'", "幾號? 'which day of the month?'; 邊年? 'which year?'"])
    s.explain("Months and dates.", "Months and dates.")
    s.explain(*WORDS_FIRST)
    s.build("一 月", "January")
    s.build("七 月", "July")
    s.build("十 二 月", "December")
    s.build("禮拜 二 幾 號 呀 ？", "What day of the month is Tuesday?")
    s.build("禮拜 二 四 號 。", "Tuesday is the 4th.")
    s.build("我 七 月 二 號 嚟 嘅 。", "I came on July 2nd.")
    s.review("邊")
    s.build("佢 邊 年 出世 㗎 ？", "What year was he born?")
    s.build("佢 一 九 四 五 年 出世 。", "He was born in 1945.")
    s.build("佢 幾 月 返 美國 呀 ？", "What month is he returning to America?")
    s.build("佢 邊 日 得閒 呀 ？", "What day is he free?")
    s.explain("幾月? 'which month?', 幾號? 'which day of the month?', 禮拜幾? 'which day of the week?', 邊年? 'which year?' "
              "In a full year-month-day question, 邊 is used throughout: 邊年邊月邊日?",
              "Which month? Which day of the month? Which day of the week? Which year?",
              "In a full date question, which is used throughout: which year, which month, which day?")
    s.listen("佢 邊 年 出世 㗎 ？", "What year was he born?")
    s.explain(*ROLE)
    s.say("Ask what day of the month Friday is.", "禮拜 五 幾 號 呀 ？", "What day of the month is Friday?")
    s.say("Say Friday is the 13th.", "禮拜 五 十 三 號 。", "Friday is the 13th.")
    s.say("Say you came on April 1st, 1963.", "我 一 九 六 三 年 四 月 一 號 嚟 嘅 。", "I came on April 1st, 1963.")
    s.say("Ask what your birth date is.", "你 邊 年 邊 月 邊 日 出世 㗎 ？", "What's your birth date?")
    s.character("號")
    out.append(s)

    # ---- Session 6: last year, this month (Notes B3; Drills 3, 7, 9, 10, 15) -------------------------------------
    s = Session(c, 17, 6, "Last year, this month",
                "Say when something happened or will happen, using last, this and next.",
                ["Say 'he came last year' and 'he's coming next month'.", "Ask 'when did he come?' and focus the answer on the time."],
                ["舊年, 今年, 出年; 上個 / 呢個 / 下個 + 月 or 禮拜.", "Past time in focus: subject + time + verb + 嘅."])
    s.explain("Last, this and next.", "Last, this and next.")
    s.explain(*WORDS_FIRST)
    s.word("舊年", "It means last year.")
    s.word("今年", "It means this year.")
    s.word("上個", "Before week or month, it means last.")
    s.build("佢 琴日 嚟 嘅 。", "He came yesterday.")
    s.build("佢 舊年 嚟 嘅 。", "He came last year.")
    s.build("佢 今年 嚟 嘅 。", "He came this year.")
    s.build("佢 上個 月 嚟 嘅 。", "He came last month.")
    s.build("佢 呢 個 禮拜 嚟 嘅 。", "He came this week.")
    s.build("佢 幾時 嚟 㗎 ？", "When did he come?")
    s.build("佢 幾時 嚟 呀 ？", "When is he coming?")
    s.build("佢 下個 月 嚟 。", "He's coming next month.")
    s.review("嘅")
    s.explain("When the time of a past event is the point, put 嘅 at the end: 佢幾時嚟㗎? 佢舊年嚟嘅 'it was last year that he came'. "
              "For a future event there is no 嘅: 佢幾時嚟呀? 佢下個月嚟.",
              "When the time of a past event is the point, end with this particle: it was last year that he came.",
              "For a future event, there is no particle: he is coming next month.")
    s.build("佢 打算 下個 禮拜 買 。", "She plans to buy it next week.")
    s.build("我 舊年 七 月 十 三 號 去 嘅 。", "I went on July 13th last year.")
    s.listen("佢 舊年 嚟 嘅 。", "He came last year.")
    s.explain(*ROLE)
    s.say("Ask when he came.", "佢 幾時 嚟 㗎 ？", "When did he come?")
    s.say("Say he came last week.", "佢 上個 禮拜 嚟 嘅 。", "He came last week.")
    s.say("Ask when she is coming.", "佢 幾時 嚟 呀 ？", "When is she coming?")
    s.say("Say she's coming in September next year.", "佢 出年 九 月 嚟 。", "She's coming in September next year.")
    s.say("Say he went back to America last month.", "佢 上個 月 返 咗 美國 。", "He went back to America last month.")
    s.character("今年")
    out.append(s)

    # ---- Session 7: Say It in Cantonese (Drills 13, 14, 16; Say It) ----------------------------------------------
    s = Session(c, 17, 7, "When were you born?",
                "Talk about dates, trips, plans and relatives.",
                ["Ask and answer about days, dates and birthdays.", "Talk about where you've been and when."],
                ["禮拜幾? 幾號? 邊年?", "舊年 / 今年 / 出年; 上個 / 下個."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they reply.")
    s.say("Ask what day of the week it is today.", "今日 禮拜 幾 呀 ？", "What day of the week is it today?")
    s.say("Ask what day of the month Thursday is.", "禮拜 四 幾 號 呀 ？", "What day of the month is Thursday?")
    s.say("Ask when they came to Hong Kong.", "你 幾時 嚟 香港 㗎 ？", "When did you come to Hong Kong?")
    s.say("They say they came last year.", "我 舊年 嚟 嘅 。", "I came last year.")
    s.say("Say you hear he arrived last month: is that right?", "聽講 你 上個 月 到 ， 係 唔 係 呀 ？",
          "I hear you arrived last month: is that right?")
    s.say("They say no, they came this month.", "唔 係 ， 我 呢 個 月 嚟 嘅 。", "No, I came this month.")
    s.say("Ask what day they are free: you'd like to ask them to dinner.", "你 禮拜 幾 得閒 呀 ？ 我 想 請 你 食飯 。",
          "What day are you free? I'd like to ask you to dinner.")
    s.say("They say: how about tomorrow?", "聽日 好 唔 好 呀 ？", "How about tomorrow?")
    s.say("Ask if they have been to England before.", "你 有 冇 去 過 英國 呀 ？", "Have you been to England before?")
    s.say("They say yes, they went in 1968 and came back last year.", "有 ， 一 九 六 八 年 去 嘅 ， 舊年 返嚟 。",
          "Yes, I went in 1968, and came back last year.")
    s.say("Ask if they have relatives in the States.", "你 喺 美國 有 冇 親戚 呀 ？", "Do you have relatives in the States?")
    s.say("They say no relatives, but a few friends in San Francisco.", "冇 親戚 ， 但係 喺 三藩市 有 幾 個 朋友 。",
          "No relatives there, but I have a few friends in San Francisco.")
    s.say("Say: be sure to come and see me when you get to San Francisco.", "到 咗 三藩市 ， 至緊要 嚟 我 度 坐 吓 啊 。",
          "Be sure to come and see me when you get to San Francisco.")
    s.character("親戚")
    out.append(s)
    return out
