"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 21: the weather and comparisons (Vol. 2 pp. 122-145).

In February, a Hong Kong native and a Taiwanese talk about the weather: which is
colder, which season is better, which place is damper. The grammar is comparison:
A 同 B 一樣 / 差唔多 'the same as', A + adjective + 過 + B 'more … than',
A 比 B + adjective, A 冇 B 咁 + adjective 'not as … as', 重 … 啲 添 'even more',
至 + adjective 'most', the amount of a difference (高過我一吋), measurable
adjectives (幾高? 幾大? 幾重?), age in 歲, and frequency words (時時, 好多時,
有時, 好少).
Source sections: Basic Conversation, Notes A and B1-3, Drills 1-17, Say It in Cantonese.
"""
CHAPTER = 21
UNIT = {
    "mainUnitId": "main-1", "number": 21, "title": "FSI 21 — Weather and comparisons",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 21, "sourcePages": "122-145",
    "description": ("Vocabulary-first conversion of FSI Lesson 21: the weather and the seasons, comparing things, "
                    "the most, height, weight and age, and how often. Covers the Basic Conversation, Notes, Drills "
                    "and Say It in Cantonese."),
}

WORDS = {
    "國語": ("gwok3 jyu5", "Mandarin (the national language)", "noun"),
    "熱": ("jit6", "hot", "adjective"),
    "凍": ("dung3", "cold", "adjective"),
    "至|zi3": ("zi3", "most (before an adjective)", "adverb", "FSI ji- (superlative); also 最 zeoi3."),
    "時時": ("si4 si4", "always; all the time", "adverb"),
    "熱天": ("jit6 tin1", "hot weather; summer", "noun"),
    "冷天": ("laang5 tin1", "cold weather; winter", "noun"),
    "覺得": ("gok3 dak1", "feel; think", "verb"),
    "比較": ("bei2 gaau3", "comparatively; rather", "adverb", "FSI béigaau."),
    "天氣": ("tin1 hei3", "weather", "noun"),
    "差唔多": ("caa1 m4 do1", "about the same; almost", "phrase", "FSI chàmhdō."),
    "濕": ("sap1", "damp; wet", "adjective"),
    "比": ("bei2", "compared with; than", "preposition"),
    "高": ("gou1", "tall; high", "adjective"),
    "吋": ("cyun3", "inch", "classifier", "FSI chyun; also written 寸."),
    "呎": ("cek3", "foot (measurement)", "classifier"),
    "歲": ("seoi3", "years of age", "classifier"),
    "幾大": ("gei2 daai6", "how old?", "phrase"),
    "重|cung5": ("cung5", "heavy", "adjective"),
    "叻": ("lek1", "smart; clever", "adjective"),
    "易": ("ji6", "easy", "adjective"),
    "難": ("naan4", "difficult", "adjective"),
    "有趣": ("jau5 ceoi3", "interesting", "adjective", "FSI yáuh cheuimeih (有趣味)."),
    "有時": ("jau5 si4", "sometimes", "adverb"),
    "好多時": ("hou2 do1 si4", "very often", "adverb"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: it's cold today (BC 1-4) ------------------------------------------------------------------------
    s = Session(c, 21, 1, "It's cold today",
                "Talk about the cold, say something is the coldest, and ask which season is better.",
                ["Say 'today is a lot colder than yesterday'.", "Ask 'do you think summer is better, or winter?'"],
                ["Adjective + 過 + B 'more … than B'.", "至 + adjective 'the most'."])
    s.explain("FSI Lesson 21. It's February in Hong Kong. A Hong Kong native talks about the weather with a native of Taiwan.",
              "Lesson twenty-one. It's February in Hong Kong. A Hong Kong native talks about the weather with a native of Taiwan.")
    s.explain(*WORDS_FIRST)
    s.word("凍", "It means cold.")
    s.build("今日 好 凍 噃 ！", "Gosh, it's cold today!")
    s.build("係 呀 。 今日 凍 過 琴日 好 多 。", "Sure is. Today is a lot colder than yesterday.")
    s.word("至|zi3", "Before an adjective, it means most.", new_meaning=True)
    s.word("時時", "It means always.")
    s.build("二 月 時時 都 係 至 凍 嘅 嘞 。", "February is always the coldest month.")
    s.word("熱天", "It means hot weather, or summer.")
    s.word("冷天", "It means cold weather, or winter.")
    s.word("覺得", "It means feel, or think.")
    s.build("噉 ， 你 覺得 熱天 好 ， 定係 冷天 好 呀 ？", "Do you think summer is better, or winter is better?")
    s.word("比較", "It means comparatively.")
    s.build("我 話 熱天 比較 好 啲 嘞 。", "I think summer is a bit better.")
    s.build("因為 我 至 怕 凍 嘅 。", "Because what I hate most is cold weather.")
    s.explain("Adjective + 過 + B means 'more … than B': 凍過琴日 'colder than yesterday'; 好多 after it means 'by far'. "
              "至 before an adjective means 'most': 至凍 'coldest'.",
              "An adjective, then pass, then B, means more than B: colder than yesterday.",
              "Most, before an adjective, makes it the most: coldest.")
    s.listen("今日 凍 過 琴日 好 多 。", "Today is a lot colder than yesterday.")
    s.explain(*ROLE)
    s.say("You are the Hong Kong native. Say it's cold today!", "今日 好 凍 噃 ！", "Gosh, it's cold today!")
    s.say("You are the Taiwanese. Say sure: today is a lot colder than yesterday.", "係 呀 。 今日 凍 過 琴日 好 多 。",
          "Sure is. Today is a lot colder than yesterday.")
    s.say("As the Hong Kong native, say February is always the coldest.", "二 月 時時 都 係 至 凍 嘅 嘞 。",
          "February is always the coldest month.")
    s.say("As the Taiwanese, ask if summer or winter is better.", "噉 ， 你 覺得 熱天 好 ， 定係 冷天 好 呀 ？",
          "Do you think summer is better, or winter?")
    s.say("As the Hong Kong native, say summer is a bit better, because you hate the cold most.",
          "我 話 熱天 比較 好 啲 嘞 。 因為 我 至 怕 凍 嘅 。", "I think summer is a bit better. Because what I hate most is the cold.")
    s.character("凍")
    out.append(s)

    # ---- Session 2: the same as here? (BC 5-10) -----------------------------------------------------------------------
    s = Session(c, 21, 2, "Is it the same as here?",
                "Compare two places' weather, and give your own preference with a reason.",
                ["Ask 'is the weather in Taiwan the same as here?'", "Say 'about the same as here, but not as damp'."],
                ["A 同 B 一樣 / 差唔多.", "A 冇 B 咁 + adjective 'not as … as'; A 比 B + adjective."])
    s.explain("What is Taiwan's weather like?", "What is Taiwan's weather like?")
    s.explain(*WORDS_FIRST)
    s.review("一樣")
    s.word("天氣", "It means the weather.")
    s.build("台灣 嘅 天氣 係 唔 係 同 呢度 一樣 㗎 ？", "Is the weather in Taiwan the same as here?")
    s.build("台灣 嘅 冷天 重 凍 啲 添 。", "Taiwan's winter is even colder.")
    s.build("噉 ， 熱天 點 呀 ？", "What's the summer like?")
    s.word("差唔多", "It means about the same.")
    s.word("濕", "It means damp.")
    s.build("同 呢度 差唔多 ， 但係 冇 呢度 咁 濕 。", "About the same as here, but not as damp as here.")
    s.word("比", "It means compared with.")
    s.build("噉 ， 我 話 香港 天氣 比 台灣 好 。", "In that case, I say Hong Kong's weather is better than Taiwan's.")
    s.build("因為 我 唔 怕 濕 ， 至 怕 凍 。", "Because I don't mind the damp, but I can't stand the cold.")
    s.build("我 就 話 台灣 天氣 比 香港 好 嘞 。", "Well, I say Taiwan's weather is better than Hong Kong's.")
    s.build("因為 我 唔 怕 凍 ， 至 怕 濕 ！", "Because I'm not bothered by cold, but I can't stand damp!")
    s.explain("A 同 B 一樣 'A is the same as B'; 差唔多 'about the same'. A 冇 B 咁 + adjective 'A is not as … as B'. "
              "A 比 B + adjective 'A is more … than B'. 重 + adjective + 啲 添 'even more'.",
              "A with B the same, means A is the same as B.",
              "Word for word, A does not have B's dampness: A is not as damp as B.",
              "A compared with B, better, means A is better than B.")
    s.listen("同 呢度 差唔多 ， 但係 冇 呢度 咁 濕 。", "About the same as here, but not as damp as here.")
    s.explain(*ROLE)
    s.say("As the Hong Kong native, ask if Taiwan's weather is the same as here.", "台灣 嘅 天氣 係 唔 係 同 呢度 一樣 㗎 ？",
          "Is the weather in Taiwan the same as here?")
    s.say("As the Taiwanese, say Taiwan's winter is even colder.", "台灣 嘅 冷天 重 凍 啲 添 。", "Taiwan's winter is even colder.")
    s.say("As the Hong Kong native, ask what summer is like.", "噉 ， 熱天 點 呀 ？", "What's the summer like?")
    s.say("As the Taiwanese, say about the same, but not as damp.", "同 呢度 差唔多 ， 但係 冇 呢度 咁 濕 。",
          "About the same as here, but not as damp as here.")
    s.say("As the Hong Kong native, say Hong Kong's weather is better: you don't mind damp, but can't stand cold.",
          "噉 ， 我 話 香港 天氣 比 台灣 好 。 因為 我 唔 怕 濕 ， 至 怕 凍 。",
          "Then I say Hong Kong's weather is better than Taiwan's. Because I don't mind the damp, but I can't stand the cold.")
    s.character("天氣")
    out.append(s)

    # ---- Session 3: taller than me (Notes B1a-b; Drills 2, 4, 7, 9) ------------------------------------------------------
    s = Session(c, 21, 3, "Taller than me",
                "Compare two things: the same, more, and not as much.",
                ["Say 'he is taller than I am' and 'he's not as tall as I am'.", "Say 'these two are equally expensive'."],
                ["A + adjective + 過 + B; A 比 B + adjective.", "A 冇 B 咁 + adjective; 兩… 一樣咁 + adjective."])
    s.explain("Comparing two things.", "Comparing two things.")
    s.explain(*WORDS_FIRST)
    s.word("高", "It means tall.")
    s.build("佢 高 過 我 。", "He is taller than I.")
    s.build("佢 比 我 高 。", "He is taller than I.")
    s.build("佢 冇 我 咁 高 。", "He's not as tall as I.")
    s.build("搭船 冇 搭飛機 咁 快 。", "Taking a ship isn't as fast as taking a plane.")
    s.word("有趣", "It means interesting.")
    s.build("打波 有趣 過 打牌 。", "Playing ball is more interesting than playing mahjong.")
    s.build("今日 同 琴日 一樣 。", "Today is the same as yesterday.")
    s.word("熱", "It means hot.")
    s.build("今日 同 琴日 一樣 咁 熱 。", "Today and yesterday are equally hot.")
    s.build("呢 兩 件 一樣 咁 貴 。", "These two are equally expensive.")
    s.build("游水 同 打波 差唔多 咁 有趣 。", "Swimming and playing ball are about equally interesting.")
    s.explain("Three ways to compare: 高過我 'taller than me'; 比我高 'taller compared with me'; 冇我咁高 'not as tall as me'. "
              "一樣咁 + adjective 'equally'.",
              "Three ways to compare: taller than me; compared with me, taller; not as tall as me.",
              "The same, so, plus an adjective, means equally.")
    s.listen("佢 冇 我 咁 高 。", "He's not as tall as I.")
    s.explain(*ROLE)
    s.say("Say Hong Kong is hotter than the US.", "香港 熱 過 美國 。", "Hong Kong is hotter than the U.S.")
    s.say("Say in August Hong Kong and Washington are equally hot.", "八 月 香港 同 華盛頓 一樣 咁 熱 。",
          "In August Hong Kong and Washington are equally hot.")
    s.say("Say Hong Kong is damper than Taiwan.", "香港 比 台灣 濕 。", "Hong Kong is damper than Taiwan.")
    s.say("Say this one isn't as pretty as that one.", "呢 件 冇 嗰 件 咁 靚 。", "This one isn't as pretty as that one.")
    s.character("高")
    out.append(s)

    # ---- Session 4: an inch taller; even prettier (Notes B1d, B2; Drills 6, 8, 12-15) -------------------------------------
    s = Session(c, 21, 4, "An inch taller",
                "Say by how much one thing exceeds another, say 'even more', and say 'the most'.",
                ["Say 'he is an inch taller than I'.", "Say 'this one is even prettier' and 'this is the biggest'."],
                ["Adjective + 過 + B + amount: 高過我一吋.", "重 + adjective + 啲 + 添; 至 + adjective."])
    s.explain("By how much.", "By how much.")
    s.explain(*WORDS_FIRST)
    s.word("吋", "It means an inch.")
    s.build("佢 高 過 我 一 吋 。", "He is taller than I by one inch.")
    s.build("佢 高 過 我 少少 。", "He is a little bit taller than I.")
    s.build("佢 比 我 高 一 吋 。", "He is taller than I by one inch.")
    s.build("呢 件 靚 好 多 。", "This one is much prettier.")
    s.build("呢 件 靚 啲 。", "This one is a little prettier.")
    s.build("呢 件 重 靚 啲 添 ！", "This one is even prettier!")
    s.build("佢 高 四 吋 。", "He is taller by four inches.")
    s.build("呢 個 至 大 。", "This one is the biggest.")
    s.build("至 大 嗰 個 幾 多 錢 呀 ？", "How much does the biggest one cost?")
    s.build("我 要 至 平 嗰 件 。", "I want the cheapest one.")
    s.explain("The amount of the difference comes last: 高過我一吋 'an inch taller than me'. With only one thing stated, the "
              "adjective alone compares: 呢件靚啲 'this one is prettier'. 重…啲添 'even more'.",
              "The amount of the difference comes last: taller than me, one inch.",
              "With one thing stated, the adjective and a little compares it: this one is prettier.")
    s.listen("呢 件 重 靚 啲 添 ！", "This one is even prettier!")
    s.explain(*ROLE)
    s.say("Say these trousers are an inch longer than those.", "呢 條 褲 長 過 嗰 條 一 吋 。",
          "These trousers are an inch longer than these.")
    s.say("Say give me the shorter ones.", "畀 條 短 啲 嘅 我 啦 。", "Give me the shorter ones.")
    s.say("Say this shirt is a dollar cheaper.", "呢 件 恤衫 平 一 蚊 。", "This shirt is one dollar cheaper.")
    s.say("Say OK, give me the cheaper one.", "好 ， 畀 件 平 啲 嘅 我 啦 。", "OK, give me the cheaper one.")
    s.character("比")
    out.append(s)

    # ---- Session 5: how old, how tall? (Culture note; Note B3; Drill 5) ---------------------------------------------------
    s = Session(c, 21, 5, "How old? How tall?",
                "Ask and give age, height and weight.",
                ["Ask 'how old is your father?' and answer '55; three years older than my mother'.",
                 "Say 'my elder brother is six feet tall, but I'm just five foot ten'."],
                ["幾大? 'how old?'; 歲 'years old'.", "幾 + adjective? 'how …?'; number + measure + adjective."])
    s.explain("Age, height and weight.", "Age, height and weight.")
    s.explain(*WORDS_FIRST)
    s.word("幾大", "It means how old?")
    s.word("歲", "It means years of age.")
    s.build("你 爸爸 幾大 呀 ？", "How old is your father?")
    s.build("佢 五 十 五 歲 。 佢 大 過 我 媽媽 三 歲 。", "He's 55 years old. He's three years older than my mother.")
    s.build("我 細 過 佢 兩 歲 。", "I'm two years younger than he.")
    s.build("你 爸爸 幾 高 呀 ？", "How tall is your father?")
    s.word("呎", "It means a foot, in measurement.")
    s.build("我 哥哥 六 呎 高 ， 但係 我 淨係 五 呎 十 吋 。", "My elder brother is six feet tall, but I'm just five foot ten.")
    s.word("重|cung5", "It means heavy.")
    s.build("呢 張 枱 有 幾 重 呀 ？", "How heavy is this table?")
    s.build("呢 張 枱 四 呎 長 。", "This table is four feet in length.")
    s.explain("A Chinese child counts as one year old at birth, and gains a year at every Chinese New Year, so 歲 is only roughly "
              "'years old'. 幾 + adjective? asks how much: 幾高? 'how tall?' 大 and 細 compare ages: 大過 'older than'.",
              "A Chinese child counts as one year old at birth, and gains a year at every Chinese New Year.",
              "How, plus an adjective, asks how much: how tall? Big and small compare ages: older, younger.")
    s.listen("你 爸爸 幾大 呀 ？", "How old is your father?")
    s.explain(*ROLE)
    s.say("Ask how old they are.", "你 幾大 呀 ？", "How old are you?")
    s.say("Say you are twenty-five.", "我 二 十 五 歲 。", "I'm twenty-five.")
    s.say("Ask how tall their brother is.", "你 細佬 幾 高 呀 ？", "How tall is your younger brother?")
    s.say("Ask if the new table they bought is very heavy.", "你 買 嗰 張 新 枱 係 唔 係 好 重 呀 ？",
          "Is that new table you bought very heavy?")
    s.say("They say not as heavy as the old one.", "冇 舊 嗰 張 咁 重 。", "Not as heavy as our old one.")
    s.character("歲")
    out.append(s)

    # ---- Session 6: always, sometimes, rarely (Drill 17) -------------------------------------------------------------------
    s = Session(c, 21, 6, "Always, sometimes, rarely",
                "Say how often you do something, and say what is easy or hard.",
                ["Say 'I always eat out' and 'I rarely eat out'.", "Ask 'which is easier: Mandarin or Cantonese?'"],
                ["時時 / 好多時 / 有時 / 好少 before the verb.", "易 'easy'; 難 'difficult'; 叻 'smart'."])
    s.explain("How often.", "How often.")
    s.explain(*WORDS_FIRST)
    s.build("我 時時 都 出街 食飯 嘅 。", "I always eat out.")
    s.word("好多時", "It means very often.")
    s.build("我 好多時 都 出街 食飯 嘅 。", "I eat out very often.")
    s.word("有時", "It means sometimes.")
    s.build("我 有時 出街 食飯 。", "Sometimes I eat out.")
    s.review("好少")
    s.build("我 好少 出街 食飯 。", "I seldom eat out.")
    s.build("我 日日 都 睇電視 嘅 。", "I watch television every day.")
    s.word("易", "It means easy.")
    s.word("難", "It means difficult.")
    s.word("國語", "It means Mandarin.")
    s.build("你 話 國語 易 ， 定係 廣東話 易 呀 ？", "Which do you think is easier: Mandarin or Cantonese?")
    s.build("我 話 國語 易 過 廣東話 。", "I think Mandarin is easier than Cantonese.")
    s.build("廣東話 比較 難 學 ， 但係 好 有趣 。", "It's comparatively hard to learn, but it's very interesting.")
    s.word("叻", "It means smart, or clever.")
    s.build("佢 個 仔 冇 李 太太 個 仔 咁 叻 。", "Her son isn't as smart as Mrs Lee's.")
    s.explain("Frequency words go before the verb; 時時, 好多時 and 日日 take 都, and the sentence often ends with 嘅.",
              "How-often words go before the verb.",
              "Always, very often and every day take also before the verb.")
    s.listen("我 好少 出街 食飯 。", "I seldom eat out.")
    s.explain(*ROLE)
    s.say("Say you often go out to have tea on Sundays.", "我哋 禮拜 日 好多時 都 出去 飲 茶 。",
          "We often go out to have tea on Sundays.")
    s.say("They say their husband works on Sundays, so they rarely go out on Sunday.",
          "我 先生 禮拜 日 要 返工 ， 所以 我哋 禮拜 日 好少 出去 。",
          "My husband has to work on Sundays, so we rarely go out on Sunday.")
    s.say("Ask if Cantonese is hard to learn.", "廣東話 難 唔 難 學 呀 ？", "Is Cantonese hard to learn?")
    s.say("Ask if her daughter is smart.", "佢 個 女|neoi2 叻 唔 叻 呀 ？", "Is her daughter smart?")
    s.character("易")
    out.append(s)

    # ---- Session 7: Say It in Cantonese --------------------------------------------------------------------------------------
    s = Session(c, 21, 7, "Hotter than yesterday",
                "Compare weather, places, people and prices.",
                ["Compare with 過, 比 and 冇…咁.", "Ask and answer how old, how tall and how often."],
                ["Adjective + 過; 比; 冇…咁; 一樣.", "至 + adjective; 重…啲添."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they reply.")
    s.say("Say it's hot today!", "今日 好 熱 噃 ！", "My, it's hot today!")
    s.say("They say yes, it's hotter than yesterday.", "係 呀 ， 熱 過 琴日 。", "Yes, it's hotter than yesterday.")
    s.say("Say you think Washington is a bit hotter.", "我 覺得 華盛頓 熱 啲 。", "I think Washington is a bit hotter.")
    s.say("They say they like hot weather, not cold.", "我 鍾意 熱天 ， 唔 鍾意 冷天 。", "I like hot weather, I don't like cold weather.")
    s.say("Ask how old their father is.", "你 爸爸 幾大 呀 ？", "How old is your father?")
    s.say("They say he's 55, three years older than their mother.", "佢 五 十 五 歲 ， 大 過 我 媽媽 三 歲 。",
          "He's 55 years old. He's three years older than my mother.")
    s.say("Ask how much the biggest one costs.", "至 大 嗰 個 幾 多 錢 呀 ？", "How much does the biggest one cost?")
    s.say("They say the biggest is twenty dollars.", "至 大 嗰 個 二 十 蚊 。", "The biggest is $20.00.")
    s.say("Ask which they think is easier: Mandarin or Cantonese.", "你 話 國語 易 ， 定係 廣東話 易 呀 ？",
          "Which do you think is easier: Mandarin or Cantonese?")
    s.say("They say Mandarin is easier than Cantonese.", "我 話 國語 易 過 廣東話 。", "I think Mandarin is easier than Cantonese.")
    s.say("Say these trousers aren't as wide as those.", "呢 條 褲 冇 嗰 條 咁 闊 。", "These trousers aren't as wide as those.")
    s.character("天氣")
    out.append(s)
    return out
