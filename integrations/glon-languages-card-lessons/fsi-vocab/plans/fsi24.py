"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 24: tea on the veranda (Vol. 2 pp. 195-218).

One hot summer afternoon Mrs Brown asks Ah Sei, her servant, to make tea; it looks like
rain, the windows must be closed, the tea goes cold, the cup nearly breaks. The grammar
is 會 'likely to; will probably' (會落雨), 擺 'put' + place, 快啲 'hurry and …' or
'… faster', 啦 for friendly advice, 好彩…啫 'luckily…, at least', adjective + 咗 'has
become' (凍咗), verb + 過 + measure 'another (as a replacement)' against 多 'one more',
嚟 'in order to', and result compounds (跌爛, 倒瀉).
Source sections: Basic Conversation, Notes 1-9, Drills 1-16, Say It in Cantonese.
"""
CHAPTER = 24
UNIT = {
    "mainUnitId": "main-1", "number": 24, "title": "FSI 24 — Tea on the veranda",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 24, "sourcePages": "195-218",
    "description": ("Vocabulary-first conversion of FSI Lesson 24: asking for tea, rain coming, putting things in "
                    "places, things that have gone cold, replacements, and accidents around the house. Covers the "
                    "Basic Conversation, Notes, Drills and Say It in Cantonese."),
}

WORDS = {
    "沖涼房": ("cung1 loeng4 fong2", "bathroom", "noun"),
    "玻璃": ("bo1 lei1", "glass (the material)", "noun"),
    "今次": ("gam1 ci3", "this time", "noun"),
    "戴": ("daai3", "wear (a watch, glasses, a hat)", "verb"),
    "哎吔": ("aai1 jaa3", "aiya! (dismay)", "interjection"),
    "估": ("gu2", "guess; suppose", "verb"),
    "份": ("fan6", "measure word for a newspaper or document", "classifier"),
    "托盤": ("tok3 pun2", "tray", "noun"),
    "低": ("dai1", "down (after a verb)", "particle"),
    "阿四": ("aa3 sei3", "Ah Sei (a servant's name)", "name"),
    "沖": ("cung1", "make (tea); infuse", "verb"),
    "沖茶": ("cung1 caa4", "make tea", "verb"),
    "壺": ("wu2", "pot; measure word for a potful", "classifier"),
    "騎樓": ("ke4 lau2", "veranda; balcony", "noun"),
    "涼": ("loeng4", "cool", "adjective"),
    "會": ("wui5", "likely to; will probably", "auxiliary"),
    "落雨": ("lok6 jyu5", "rain", "verb"),
    "客廳": ("haak3 teng1", "living room", "noun"),
    "擺": ("baai2", "put; place", "verb", "FSI jài (擠)."),
    "窗": ("coeng1", "window", "noun"),
    "閂": ("saan1", "close; shut", "verb"),
    "沖過": ("cung1 gwo3", "make another (as a replacement)", "verb"),
    "倒瀉": ("dou2 se2", "spill", "verb"),
    "弊喇": ("bai6 laa3", "oh no! blast!", "interjection", "FSI Baihlaak."),
    "塊": ("faai3", "piece; measure word for a cloth", "classifier"),
    "抹": ("maat3", "wipe", "verb"),
    "跌爛": ("dit3 laan6", "break by dropping", "verb"),
    "好彩": ("hou2 coi2", "luckily", "adverb", "FSI hóuchói."),
    "茶壺": ("caa4 wu2", "teapot", "noun"),
    "房": ("fong2", "room", "noun"),
    "廚房": ("ceoi4 fong2", "kitchen", "noun"),
    "書房": ("syu1 fong2", "study (room)", "noun"),
    "床": ("cong4", "bed", "noun"),
    "閂門": ("saan1 mun4", "close the door", "verb"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: a pot of tea (BC 1-6) -----------------------------------------------------------------------------------
    s = Session(c, 24, 1, "A pot of tea",
                "Ask for tea to be made, say where you'll drink it, and say it looks like rain.",
                ["Say 'Ah Sei, would you please make me a pot of tea?'", "Say 'it looks like it's going to rain'."],
                ["會 + verb 'likely to'.", "涼啲 'cooler'."])
    s.explain("FSI Lesson 24. At home one hot summer afternoon, Mrs Brown realises she is thirsty.",
              "Lesson twenty-four. At home one hot summer afternoon, Mrs Brown realises she is thirsty.")
    s.explain(*WORDS_FIRST)
    s.build("飲 杯 茶 至 得 。", "I'll have a cup of tea: that'll do it.")
    s.word("沖茶", "It means make tea.")
    s.word("沖", "It means make, of tea.")
    s.word("壺", "It means a pot, a potful.")
    s.word("阿四", "It is a name: Ah Sei, the servant.")
    s.build("阿四 ， 唔該 你 沖 壺 茶 畀 我 啦 。", "Ah Sei, would you please make me a pot of tea?")
    s.build("喺 邊度 飲 呀 ， 太太 ？", "Where would you like to drink it, ma'am?")
    s.word("騎樓", "It means a veranda.")
    s.word("涼", "It means cool.")
    s.build("騎樓 涼 啲 ， 出去 騎樓 啦 。", "It's cooler on the veranda: I'll go out to the veranda.")
    s.word("會", "It means likely to.")
    s.word("落雨", "It means rain.")
    s.build("好似 會 落雨 噃 。", "It looks like it's going to rain.")
    s.explain("會 before a verb means 'likely to, will probably': 會落雨 'it's likely to rain'. 太太 is how a servant addresses the "
              "mistress of the house. Ah Sei is a servant's name.",
              "Likely to, before a verb, says what will probably happen: it is likely to rain.",
              "Missus is how a servant addresses the mistress of the house.")
    s.listen("好似 會 落雨 噃 。", "It looks like it's going to rain.")
    s.explain(*ROLE)
    s.say("You are Mrs Brown. Ask the servant to make you a pot of tea.", "阿四 ， 唔該 你 沖 壺 茶 畀 我 啦 。",
          "Ah Sei, would you please make me a pot of tea?")
    s.say("You are the servant. Ask where she would like to drink it.", "喺 邊度 飲 呀 ， 太太 ？", "Where would you like to drink it, ma'am?")
    s.say("As Mrs Brown, say it's cooler on the veranda.", "騎樓 涼 啲 ， 出去 騎樓 啦 。", "It's cooler on the veranda: I'll go out there.")
    s.say("As the servant, say it looks like rain.", "好似 會 落雨 噃 。", "It looks like it's going to rain.")
    s.character("沖茶")
    out.append(s)

    # ---- Session 2: close the windows (BC 7-12; Notes 2, 3) ---------------------------------------------------------------
    s = Session(c, 24, 2, "Close the windows",
                "Say where to put something, and ask someone to hurry and do something.",
                ["Say 'I'll put it on this table, is that all right?'", "Say 'please hurry and close the windows for me'."],
                ["擺 + 喺 + place 'put it…'.", "快啲 + verb 'hurry and…'."])
    s.explain("It starts to rain.", "It starts to rain.")
    s.explain(*WORDS_FIRST)
    s.word("客廳", "It means the living room.")
    s.build("噉 ， 就 喺 客廳 呢度 啦 。", "Well, here in the living room then.")
    s.word("擺", "It means put.")
    s.build("擺 喺 呢 張 枱 ， 好 唔 好 呀 ？", "I'll put it on this table: is that all right?")
    s.build("好 啦 。", "Fine.")
    s.build("呀 ， 真係 落雨 添 噃 ！", "Oh-oh, it is raining!")
    s.word("窗", "It means a window.")
    s.word("閂", "It means close.")
    s.build("唔該 你 去 閂 咗 啲 窗 先 啦 。", "Please go close the windows for me first.")
    s.review("快啲")
    s.build("唔該 你 快啲 同 我 去 閂 咗 啲 窗 先 啦 。", "Please hurry and close the windows for me.")
    s.build("擺 喺 騎樓 啦 。", "Put it on the veranda.")
    s.word("低", "After a verb, it means down.")
    s.build("擺 低 啦 。", "Put it down.")
    s.explain("擺 'put' needs a place or a suffix after it: 擺喺枱度 'put it on the table', 擺低 'put it down'. 快啲 before a verb "
              "means 'hurry and…'; after it, 'faster': 食快啲 'eat faster'.",
              "Put needs a place, or a suffix, after it: put it on the table; put it down.",
              "Quickly, before a verb, means hurry and. After a verb, it means faster.")
    s.listen("唔該 你 快啲 同 我 去 閂 咗 啲 窗 先 啦 。", "Please hurry and close the windows for me.")
    s.explain(*ROLE)
    s.say("As Mrs Brown, say here in the living room, then.", "噉 ， 就 喺 客廳 呢度 啦 。", "Well, here in the living room then.")
    s.say("As the servant, say you'll put it on this table: all right?", "擺 喺 呢 張 枱 ， 好 唔 好 呀 ？",
          "I'll put it on this table: is that all right?")
    s.say("As Mrs Brown, say oh, it is raining! Please hurry and close the windows.",
          "呀 ， 真係 落雨 添 噃 ！ 唔該 你 快啲 同 我 去 閂 咗 啲 窗 先 啦 。",
          "Oh-oh, it is raining! Please hurry and close the windows for me.")
    s.word("茶壺", "It means a teapot.")
    s.word("托盤", "It means a tray.")
    s.say("Ask her to put the teapot on the tray.", "唔該 你 擺 個 茶壺 喺 托盤 度 啦 。", "Please put the teapot on the tray.")
    s.character("窗")
    out.append(s)

    # ---- Session 3: the tea's gone cold (BC 13-16; Notes 6, 7) -------------------------------------------------------------
    s = Session(c, 24, 3, "The tea's gone cold",
                "Say something has become cold, and ask for a replacement or one more.",
                ["Say 'the tea's gotten cold: let me make you another hot one'.", "Say 'the tea's all drunk up: please make another potful'."],
                ["Adjective + 咗 'has become'.", "Verb + 過 + measure 'a replacement'; verb + 多 + measure 'one more'."])
    s.explain("The servant feels the teapot.", "The servant feels the teapot.")
    s.explain(*WORDS_FIRST)
    s.build("啲 茶 凍 咗 嘞 。", "The tea's gotten cold.")
    s.word("沖過", "It means make another, as a replacement.")
    s.build("等 我 同 你 沖過 壺 熱 嘅 啦 。", "Let me make you another hot one.")
    s.build("唔該 。", "Thanks.")
    s.build("啲 湯 唔 好 飲 ， 凍 嘅 。", "The soup doesn't taste good: it's cold.")
    s.build("啲 湯 凍 咗 ， 唔 好 飲 嘅 。", "The soup has gotten cold: it doesn't taste good.")
    s.build("啲 茶 飲 晒 嘞 ， 沖 多 壺 嚟 啦 。", "The tea's all drunk up. Please make an additional potful.")
    s.word("塊", "It is the measure word for a piece, like a cloth.")
    s.review("布")
    s.word("抹", "It means wipe.")
    s.build("拎 塊 布 嚟 抹 。", "Bring a cloth to wipe it up.")
    s.build("佢 買 好 多 嘢 嚟 請客 。", "She bought a lot of things to have a dinner party.")
    s.explain("An adjective + 咗 describes a change: 凍咗 'has gone cold'. Verb + 過 + measure means 'another, to replace it'; "
              "verb + 多 + measure, 'one more, in addition'. 嚟 between two verb phrases means 'in order to': 拎布嚟抹.",
              "An adjective, and the suffix for done, describes a change: it has gone cold.",
              "A verb, pass, and a measure word, means another, to replace it. A verb, more, and a measure word, means one more.",
              "Come, between two verb phrases, means in order to.")
    s.listen("等 我 同 你 沖過 壺 熱 嘅 啦 。", "Let me make you another hot one.")
    s.explain(*ROLE)
    s.say("As the servant, say the tea's gone cold: let me make you another hot one.", "啲 茶 凍 咗 嘞 。 等 我 同 你 沖過 壺 熱 嘅 啦 。",
          "The tea's gotten cold. Let me make you another hot one.")
    s.say("As Mrs Brown, say thanks.", "唔該 。", "Thanks.")
    s.say("Say the tea's all drunk up: please make another potful.", "啲 茶 飲 晒 嘞 ， 沖 多 壺 嚟 啦 。",
          "The tea's all drunk up. Please make an additional potful.")
    s.say("Ask why he isn't drinking his tea.", "你 點解 唔 飲 茶 呀 ？", "How come you're not drinking your tea?")
    s.say("They say because it's already cold.", "因為 已經 凍 咗 。", "Because it's already cold.")
    s.character("凍")
    out.append(s)

    # ---- Session 4: be careful! (BC 17-24; Notes 5, 9) ---------------------------------------------------------------------
    s = Session(c, 24, 4, "Be careful!",
                "Warn someone, react to an accident, and say it could have been worse.",
                ["Say 'be careful! Don't spill it!' and 'blast! I did spill it!'", "Say 'it's lucky you didn't break the cup'."],
                ["小心呀，唔好… 'be careful, don't…'.", "好彩…啫 'luckily, at least…'; result compounds 跌爛, 倒瀉."])
    s.explain("The servant brings the fresh tea.", "The servant brings the fresh tea.")
    s.explain(*WORDS_FIRST)
    s.word("倒瀉", "It means spill.")
    s.build("小心 呀 ， 唔好 倒瀉 呀 ！", "Be careful! Don't spill it!")
    s.word("弊喇", "It means: oh no!")
    s.build("弊喇 ！ 真係 倒瀉 咗 添 ！", "Blast! I did spill it!")
    s.build("快啲 拎 塊 布 嚟 抹 啦 。", "Hurry and get a cloth to wipe it up.")
    s.word("跌爛", "It means break by dropping.")
    s.word("好彩", "It means luckily.")
    s.build("好彩 冇 跌爛 隻 杯 啫 。", "It's lucky that you didn't break the cup.")
    s.build("佢 跌爛 咗 隻 杯 。", "She broke the cup.")
    s.build("佢 冇 跌爛 隻 杯 。", "She didn't break the cup.")
    s.build("佢 有 冇 跌爛 隻 杯 呀 ？", "Did she break the cup?")
    s.build("我 好 小心 嘅 啦 ， 唔 會 倒瀉 嘅 。", "I'm being very careful: I won't spill it.")
    s.explain("Result compounds pair an action with its result: 跌爛 'drop + break', 倒瀉 'pour + spill'. They work like single "
              "verbs: 跌爛咗, 冇跌爛, 有冇跌爛? 好彩…啫 means 'at least it's lucky that…'.",
              "Result compounds pair an action with its result: drop and break; pour and spill.",
              "Luckily, and the particle for only, means: at least it is lucky that.")
    s.listen("好彩 冇 跌爛 隻 杯 啫 。", "It's lucky that you didn't break the cup.")
    s.explain(*ROLE)
    s.say("As Mrs Brown, say be careful, don't spill it!", "小心 呀 ， 唔好 倒瀉 呀 ！", "Be careful! Don't spill it!")
    s.say("As the servant, say blast, I did spill it!", "弊喇 ！ 真係 倒瀉 咗 添 ！", "Blast! I did spill it!")
    s.say("As Mrs Brown, say hurry and get a cloth to wipe it up.", "快啲 拎 塊 布 嚟 抹 啦 。", "Hurry and get a cloth to wipe it up.")
    s.say("Say it's lucky she didn't break the cup.", "好彩 冇 跌爛 隻 杯 啫 。", "It's lucky that you didn't break the cup.")
    s.say("Say be careful, don't break the dishes.", "小心 呀 ， 唔好 跌爛 啲 碟 呀 ！", "Be careful not to break the dishes!")
    s.character("小心")
    out.append(s)

    # ---- Session 5: rooms of the house (vocabulary list; Drills 7-9) ---------------------------------------------------------
    s = Session(c, 24, 5, "Rooms of the house",
                "Name the rooms of a house, and say where things are or should go.",
                ["Say 'put them on the bed' and 'he's in the living room reading the paper'.", "Ask 'where did you put the tray?'"],
                ["擺 + 喺 + place.", "Rooms: 房, 廚房, 書房, 客廳."])
    s.explain("Around the house.", "Around the house.")
    s.explain(*WORDS_FIRST)
    s.word("房", "It means a room.")
    s.word("廚房", "It means the kitchen.")
    s.word("書房", "It means a study.")
    s.word("床", "It means a bed.")
    s.build("啲 衫 擺 喺 邊度 呀 ？", "Where shall I put the clothes?")
    s.build("擺 喺 張 床 度 啦 。", "Put them on the bed.")
    s.build("細佬 喺 邊度 呀 ？", "Where's Younger Brother?")
    s.build("佢 喺 客廳 睇 報紙 。", "He's in the living room reading the paper.")
    s.build("你 擺 咗 個 托盤 喺 邊度 呀 ？", "Where did you put the tray?")
    s.build("我 擺 咗 喺 廚房 。", "I put it in the kitchen.")
    s.word("閂門", "It means close the door.")
    s.build("唔該 你 閂門 啦 。", "Please close the door.")
    s.explain("A place word + 度 makes 'on the bed', 'on the table': 張床度, 張枱度.",
              "A place, and this word for place, makes: on the bed, on the table.")
    s.listen("佢 喺 客廳 睇 報紙 。", "He's in the living room reading the paper.")
    s.explain(*ROLE)
    s.say("Ask where you should put the clothes.", "啲 衫 擺 喺 邊度 呀 ？", "Where shall I put the clothes?")
    s.say("They say put them on the bed.", "擺 喺 張 床 度 啦 。", "Put them on the bed.")
    s.word("份", "It is the measure word for a newspaper.")
    s.say("Say you left the newspaper on the veranda.", "我 擺 咗 份 報紙 喺 騎樓 。", "I left the newspaper on the veranda.")
    s.say("They say they'll go get it for you.", "我 去 同 你 拎 啦 。", "I'll go get it for you.")
    s.character("房")
    out.append(s)

    # ---- Session 6: will it rain? (Notes 1, 4; Drills 6, 15) ---------------------------------------------------------------
    s = Session(c, 24, 6, "Will it rain today?",
                "Say what is likely, give friendly advice, and say something has happened to you.",
                ["Ask 'do you think it'll rain today?' and answer 'not likely'.", "Say 'it's likely to be colder today than yesterday'."],
                ["會 / 唔會 / 會唔會?", "Adjective + 咗: 凍咗, 濕咗, 舊咗."])
    s.explain("Predictions.", "Predictions.")
    s.build("今日 會 落雨 嘅 。", "It's going to rain today.")
    s.build("今日 唔 會 落雨 嘅 。", "It's not going to rain today.")
    s.build("今日 會 唔 會 落雨 呀 ？", "Is it going to rain today?")
    s.word("估", "It means guess, or suppose.")
    s.build("你 估 今日 會 唔 會 凍 呀 ？", "Do you suppose it's going to be cold today?")
    s.build("今日 會 凍 過 琴日 。", "It's likely to be colder today than yesterday.")
    s.word("哎吔", "It means: aiya! A cry of dismay.")
    s.build("哎吔 ！ 天氣 凍 咗 。", "Aiya! The weather has gotten cold!")
    s.build("好彩 我 帶 咗 件 冷衫=w:冷衫:laang1-saam1 嚟 。", "Fortunately I brought a sweater.")
    s.review("錶")
    s.build("我 嘅 錶 唔見 咗 。", "My watch has vanished!")
    s.word("戴", "It means wear, of a watch or glasses.")
    s.build("對唔住 ， 我 今日 冇 戴 錶 。", "I'm sorry, I didn't wear a watch today.")
    s.explain("會 'likely to' takes 唔 for the negative and 會唔會? for the question. 好彩 'luckily' starts a sentence.",
              "Likely to takes not for the negative, and likely not likely, for the question.",
              "Luckily starts a sentence.")
    s.listen("今日 會 唔 會 落雨 呀 ？", "Is it going to rain today?")
    s.explain(*ROLE)
    s.say("Ask if they think it'll rain today.", "你 估 今日 會 唔 會 落雨 呀 ？", "Do you think it'll rain today?")
    s.say("They say it's not likely.", "唔 會 嘅 。", "It's not likely to rain.")
    s.say("Ask if they could tell you what time it is now.", "唔該 你 話 我 知 而家 幾 點 鐘 呀 ？",
          "Could you please tell me what time it is now?")
    s.say("They say sorry, they didn't wear a watch today.", "對唔住 ， 我 今日 冇 戴 錶 。", "I'm sorry, I didn't wear a watch today.")
    s.character("會")
    out.append(s)

    # ---- Session 7: Say It in Cantonese -----------------------------------------------------------------------------------
    s = Session(c, 24, 7, "Take care!",
                "Handle everyday household moments: weather, putting things away, accidents.",
                ["Warn and react.", "Ask where things are, and ask for replacements."],
                ["會; 擺喺; 快啲.", "凍咗; 沖過 / 沖多; 好彩."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they reply.")
    s.say("Say it looks like rain.", "好似 會 落雨 噃 。", "It looks like rain.")
    s.say("They say they'll go close the windows.", "我 去 閂 窗 啦 。", "I'll go close the windows.")
    s.say("Say take care, don't spill the beer!", "小心 呀 ， 唔好 倒瀉 啲 啤酒 呀 ！", "Take care! Don't spill the beer!")
    s.say("They say: oh no, I spilled it! Quick, bring a cloth to wipe it up!", "弊喇 ！ 倒瀉 咗 ！ 快啲 拎 塊 布 嚟 抹 啦 ！",
          "Oh no, I spilled it! Quick, bring a cloth to wipe it up!")
    s.say("Say this skirt is too long.", "呢 條 裙 太 長 。", "This skirt is too long.")
    s.say("They say well then, wear a shorter one.", "噉 ， 着 條 短 啲 嘅 啦 。", "Well then, wear a shorter one.")
    s.word("今次", "It means this time.")
    s.say("Ask what they broke this time.", "你 今次 跌爛 咗 咩嘢 呀 ？", "What did you break this time?")
    s.word("玻璃", "It means glass, the material.")
    s.say("They say just a water glass, that's all.", "跌爛 咗 隻 玻璃 杯 啫 。", "Just a water glass, that's all.")
    s.word("沖涼房", "It means the bathroom.")
    s.say("Say there aren't any towels in the bathroom.", "沖涼房 冇 毛巾 。", "There aren't any towels in the bathroom.")
    s.say("They ask the servant to take some towels into the bathroom.", "阿四 ， 唔該 你 拎 啲 毛巾 入 沖涼房 啦 。",
          "Ah Sei, would you please take some towels into the bathroom.")
    s.character("落雨")
    out.append(s)
    return out
