"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 16: what did you do yesterday? (Vol. 2 pp. 1-22).

Sessions 2-7, appended to the existing unit unit-fsi-original-16, whose Session 1
(琴日/今日/聽日, 過海, 打麻雀, 睇戲, 睇電視, 游水) is unchanged. Three colleagues
talk about Sunday. The grammar is past and non-past forms (冇 + verb 'didn't',
有冇 + verb? 'did you?', against 唔 + verb and verb-唔-verb?), verb + 咗 for
an accomplishment within a general activity, 嚟 'have been (and come back)' and
'that's what I did', 第二 'other', 淨係 'only', 得閒/唔得閒, and contradicting
an impression (有! 買咗喇).
Source sections: Basic Conversation, Notes 1-7, Drills 1-11, Say It in Cantonese.
"""
CHAPTER = 16
EXTENDS = "unit-fsi-original-16"

WORDS = {
    "行公司": ("haang4 gung1 si1", "go window-shopping", "verb", "FSI hàahng gūngsī."),
    "火機": ("fo2 gei1", "cigarette lighter", "noun", "FSI dáfógēi (打火機); this course uses the short form 火機. Tutor to advise."),
    "第二": ("dai6 ji6", "other; another (before a measure word)", "determiner"),
    "淨係": ("zing6 hai6", "only; just", "adverb"),
    "嚟|lai4": ("lai4", "particle: have been (and come back); that's what I did", "particle",
               "FSI -làih after a verb phrase."),
    "戲院": ("hei3 jyun2", "cinema; movie theatre", "noun"),
    "豪華戲院": ("hou4 waa4 hei3 jyun2", "the Hoover Theatre (Hong Kong)", "name",
               "FSI Hòuh Wàh Heiyún. Characters as this course writes them; tutor to confirm."),
    "戲": ("hei3", "film; movie; play", "noun"),
    "齣": ("ceot1", "measure word for films", "classifier"),
    "時間": ("si4 gaan3", "time", "noun"),
    "得閒": ("dak1 haan4", "free; at leisure", "adjective"),
    "唔得閒": ("m4 dak1 haan4", "busy; not free", "adjective"),
    "呢排": ("ni1 paai2", "lately; these days", "noun", "FSI nīpáai."),
    "有事": ("jau5 si6", "have something to do; be busy", "phrase"),
    "麻雀": ("maa4 zoek3", "mahjong", "noun"),
    "喇": ("laa3", "particle: there! (a fact, now settled)", "particle"),
    "打波": ("daa2 bo1", "play ball", "verb"),
    "請客": ("ceng2 haak3", "have a dinner party; treat guests", "verb", "FSI chéng haak."),
    "細路哥": ("sai3 lou6 go1", "child; children", "noun"),
}

ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)
WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
LAI = "嚟|lai4"


def sessions(c, Session):
    out = []

    # ---- Session 2: what did you do over there? (BC 3-8; Notes 3, 6) -------------------------------------
    s = Session(c, 16, 2, "What did you buy?",
                "Say what you did yesterday and what you got, and say 'only' and 'nothing else'.",
                ["Say 'I went window-shopping with my wife; I bought a lighter'.", "Say 'no, just the lighter'."],
                ["The plain verb sets the scene; verb + 咗 tells what you got done: 買咗個火機.",
                 "第二啲嘢 'other things'; 淨係…啫 'only'."])
    s.explain("FSI Lesson 16, continued. Three colleagues talk about what they did on Sunday.",
              "Lesson sixteen, continued. Three colleagues talk about what they did on Sunday.")
    s.explain(*WORDS_FIRST)
    s.build("你 琴日 去 邊度 呀 ？", "Where did you go yesterday?")
    s.build("我 琴日 過海 。", "I went over to Kowloon yesterday.")
    s.build("過海 做 咩嘢 呀 ？", "What did you do over there?")
    s.word("行公司", "It means go window shopping.")
    s.build("我 同 我 太太 去 行公司 。", "I went window-shopping with my wife.")
    s.build("有 冇 買 嘢 呀 ？", "Did you buy anything?")
    s.word("火機", "It means a cigarette lighter.")
    s.build("有 ， 買 咗 個 火機 。", "Yeah, I got a cigarette lighter.")
    s.word("第二", "Before a measure word it means other.")
    s.build("冇 買 第二 啲 嘢 啊 ？", "You didn't buy anything else, huh?")
    s.word("淨係", "It means only, or just.")
    s.build("冇 ， 淨係 買 咗 個 火機 啫 。", "No, just the lighter.")
    s.explain("The plain verb describes the general activity: 我同我太太去行公司. Verb + 咗 tells what was accomplished in it: "
              "買咗個火機 'bought a lighter'. 有冇 + verb? asks 'did you?'; 冇 + verb 'didn't'.",
              "The plain verb describes the general activity: I went window shopping.",
              "The verb with the suffix for done says what you got done: I bought a lighter.")
    s.listen("冇 ， 淨係 買 咗 個 火機 啫 。", "No, just the lighter.")
    s.explain(*ROLE)
    s.say("You are Mrs Chan. Ask Mr Lee what he did over in Kowloon.", "過海 做 咩嘢 呀 ？", "What did you do over there?")
    s.say("You are Mr Lee. Say you went window-shopping with your wife.", "我 同 我 太太 去 行公司 。",
          "I went window-shopping with my wife.")
    s.say("As Mrs Chan, ask if he bought anything.", "有 冇 買 嘢 呀 ？", "Did you buy anything?")
    s.say("As Mr Lee, say yes, a cigarette lighter.", "有 ， 買 咗 個 火機 。", "Yeah, I got a cigarette lighter.")
    s.say("As Mrs Chan, say he didn't buy anything else, then.", "冇 買 第二 啲 嘢 啊 ？", "You didn't buy anything else, huh?")
    s.say("As Mr Lee, say no, just the lighter.", "冇 ， 淨係 買 咗 個 火機 啫 。", "No, just the lighter.")
    s.character("火機")
    out.append(s)

    # ---- Session 3: where have you been? (BC 9-14; Note 5) ------------------------------------------------
    s = Session(c, 16, 3, "Where did you two go?",
                "Ask where someone has been, say you only stayed home, and ask if someone has seen a film.",
                ["Ask 'where did you go yesterday?' with 嚟.", "Ask 'have you seen that film?' and answer 'not yet'."],
                ["去邊度嚟呀? 'where have you been?'", "齣 for films; 睇過…未呀? 'have you seen…?'"])
    s.explain("Mrs Chan asks the other two.", "Mrs Chan asks the other two.")
    s.explain(*WORDS_FIRST)
    s.word(LAI, "After a verb phrase it means: have been there, and come back.", new_meaning=True)
    s.build("你哋 呢|ne1 ？ 琴日 去 邊度 " + LAI + " 呀 ？", "How about you two? Where did you go yesterday?")
    s.build("冇 去 街 ， 淨係 喺 屋企 打牌 " + LAI + " 。", "I didn't go out: I just stayed at home and played mahjong.")
    s.word("戲院", "It means a cinema.")
    s.word("豪華戲院", "It is the name of a cinema in Hong Kong: the Hoover Theatre.")
    s.build("我 同 我 先生 去 豪華戲院 睇戲 " + LAI + " 。", "My husband and I went to the Hoover Theatre to see a movie.")
    s.word("戲", "It means a film, or a play.")
    s.word("齣", "It is the measure word for films.")
    s.build("你 睇 過 嗰 齣 戲 未 呀 ？", "Have you seen that film?")
    s.build("重 未 。", "Not yet.")
    s.explain("嚟 at the end of a past sentence about going somewhere means you have been and come back: 去邊度嚟呀? "
              "'where have you been?' 重未 'still not yet'.",
              "This particle, at the end of a past sentence, means: been there, and come back. Where have you been?",
              "Still not yet.")
    s.listen("你 睇 過 嗰 齣 戲 未 呀 ？", "Have you seen that film?")
    s.explain(*ROLE)
    s.say("As Mrs Chan, ask the other two where they went yesterday.", "你哋 呢|ne1 ？ 琴日 去 邊度 " + LAI + " 呀 ？",
          "How about you two? Where did you go yesterday?")
    s.say("You are Miss Ho. Say you didn't go out: you stayed home and played mahjong.",
          "冇 去 街 ， 淨係 喺 屋企 打牌 " + LAI + " 。", "I didn't go out: I just stayed at home and played mahjong.")
    s.say("As Mrs Chan, say you and your husband went to the Hoover Theatre to see a movie.",
          "我 同 我 先生 去 豪華戲院 睇戲 " + LAI + " 。", "My husband and I went to the Hoover Theatre to see a movie.")
    s.say("Ask Miss Ho if she has seen that film.", "你 睇 過 嗰 齣 戲 未 呀 ？", "Have you seen that film?")
    s.say("As Miss Ho, say not yet.", "重 未 。", "Not yet.")
    s.character("戲院")
    out.append(s)

    # ---- Session 4: free today, busy tomorrow (BC 15-18; Note 1b; Drills 1, 2) ------------------------------
    s = Session(c, 16, 4, "If I'm free today",
                "Say you had no time, and say what you'll do if you're free or busy.",
                ["Say 'I didn't have time yesterday, and didn't go'.", "Say 'if I'm free today, I'll go today; if I'm busy, I'll go tomorrow'."],
                ["得閒 'free'; 唔得閒 'busy'.", "A, 就 B: if A, then B."])
    s.explain("Miss Ho hasn't seen the film yet.", "Miss Ho hasn't seen the film yet.")
    s.explain(*WORDS_FIRST)
    s.word("時間", "It means time.")
    s.build("琴日 冇 時間 ， 冇 去 到 。", "I didn't have time yesterday, and didn't go.")
    s.word("得閒", "It means free, at leisure.")
    s.build("今日 得閒 ， 就 今日 去 。", "If I'm free today, then I'll go today.")
    s.word("唔得閒", "It means busy, not free.")
    s.build("唔得閒 ， 就 聽日 去 啦 。", "If I'm busy, then I'll go tomorrow.")
    s.word("呢排", "It means lately, or these days.")
    s.build("我 呢排 唔得閒 。", "I've been busy lately.")
    s.build("我 琴日 得閒 。", "I was free yesterday.")
    s.build("你 琴日 唔得閒 呀 ？", "Were you busy yesterday?")
    s.explain("Adjectives and verbs like 有, 喺, 係 and 鍾意 look the same for past and present: 我琴日得閒 'I was free "
              "yesterday', 我今日得閒 'I'm free today'. The time word tells you when.",
              "Adjectives, and verbs like have, be at and like, look the same for past and present.",
              "The time word tells you when: free yesterday, free today.")
    s.listen("今日 得閒 ， 就 今日 去 。", "If I'm free today, then I'll go today.")
    s.explain(*ROLE)
    s.say("As Miss Ho, say you had no time yesterday and didn't go.", "琴日 冇 時間 ， 冇 去 到 。",
          "I didn't have time yesterday, and didn't go.")
    s.say("Say if you're free today you'll go today; if you're busy, tomorrow.",
          "今日 得閒 ， 就 今日 去 。 唔得閒 ， 就 聽日 去 啦 。",
          "If I'm free today, I'll go today. If I'm busy, I'll go tomorrow.")
    s.say("Say you've been free lately.", "我 呢排 得閒 。", "I've been free lately.")
    s.say("Say the driver is busy now.", "司機 而家 唔得閒 。", "The driver is busy now.")
    s.character("時間")
    out.append(s)

    # ---- Session 5: did, didn't, will, won't (Notes 1a, 1b; Drills 2-5) --------------------------------------
    s = Session(c, 16, 5, "Did he, or will he?",
                "Make past and non-past negatives and questions correctly.",
                ["Say 'he didn't eat Western food yesterday' and 'he isn't going to tomorrow'.", "Ask 'did he?' and 'will he?'"],
                ["Past: 冇 + verb; 有冇 + verb?", "Non-past: 唔 + verb; verb 唔 verb?"])
    s.explain("Past and non-past. Most verbs keep the same form, but the negative and the question change.",
              "Past and not past. Most verbs keep the same form, but the negative and the question change.")
    s.build("佢 琴日 食 西餐 。", "He ate Western food yesterday.")
    s.build("佢 聽日 食 西餐 。", "He is going to eat Western food tomorrow.")
    s.build("佢 琴日 冇 食 西餐 。", "He didn't eat Western food yesterday.")
    s.build("佢 聽日 唔 食 西餐 。", "He's not going to eat Western food tomorrow.")
    s.build("佢 琴日 有 冇 食 西餐 呀 ？", "Did he eat Western food yesterday?")
    s.build("佢 聽日 食 唔 食 西餐 呀 ？", "Is he going to eat Western food tomorrow?")
    s.explain("Past: 冇 + verb 'didn't', 有冇 + verb? 'did…?'. Non-past: 唔 + verb 'doesn't, won't', verb 唔 verb? "
              "'does…? will…?'",
              "In the past: not have, plus a verb, means didn't. Have or not have, plus a verb, asks: did you?",
              "Not in the past: not, plus a verb. And the verb, not, verb, asks: will you?")
    s.word("有事", "It means have something to do.")
    s.build("我 琴日 有事 。", "I had some business to do yesterday.")
    s.build("你 聽日 有 冇 事 呀 ？", "Do you have any business to do tomorrow?")
    s.build("佢 琴日 冇 打麻雀 。", "He didn't play mahjong yesterday.")
    s.word("麻雀", "It means mahjong.")
    s.build("佢 聽日 打 唔 打 麻雀 呀 ？", "Is he going to play mahjong tomorrow?")
    s.build("你 琴日 有 冇 去 睇戲 呀 ？", "Did you go to the movies yesterday?")
    s.listen("佢 琴日 有 冇 食 西餐 呀 ？", "Did he eat Western food yesterday?")
    s.explain(*ROLE)
    s.say("Say he didn't come back yesterday.", "佢 琴日 冇 返嚟 。", "He didn't come back yesterday.")
    s.say("Say he won't come back tomorrow.", "佢 聽日 唔 返嚟 。", "He won't come back tomorrow.")
    s.say("Ask if he phoned you yesterday.", "佢 琴日 有 冇 打電話 畀 你 呀 ？", "Did he phone you yesterday?")
    s.say("Ask if he's going swimming tomorrow.", "佢 聽日 去 唔 去 游水 呀 ？", "Is he going swimming tomorrow?")
    s.say("Say he didn't go over to Kowloon yesterday.", "佢 琴日 冇 過海 。", "He didn't go over to Kowloon yesterday.")
    s.character("事")
    out.append(s)

    # ---- Session 6: yes I did! (Notes 5b, 7; Drills 6-9, 11) --------------------------------------------------
    s = Session(c, 16, 6, "Yes, I did!",
                "Say what you did rather than what someone thought, contradict a wrong impression, and say how many.",
                ["Say 'I played mahjong yesterday, I didn't see a movie'.", "Answer 'you didn't buy a shirt, did you?' with 'yes, I did!'"],
                ["…嚟: that's what I did (not what you thought).", "有! + verb + 咗 喇: yes I did!"])
    s.explain("Setting the record straight.", "Setting the record straight.")
    s.explain(*WORDS_FIRST)
    s.build("我 琴日 打牌 " + LAI + " ， 冇 睇戲 。", "I played mahjong yesterday; I didn't see a movie.")
    s.build("你 琴日 冇 買 恤衫 啊 ？", "You didn't buy a shirt yesterday, did you?")
    s.word("喇", "At the end it settles a fact: there!")
    s.build("有 ！ 買 咗 喇 。", "Yes, I did buy one.")
    s.build("買 咗 幾多 件 呀 ？", "How many did you buy?")
    s.build("買 咗 三 件 。", "I bought three.")
    s.word("打波", "It means play ball.")
    s.build("佢 琴日 冇 打波 啊 ？", "He didn't play ball yesterday, did he?")
    s.build("有 ， 打 " + LAI + " 。", "Yes, he did play.")
    s.word("請客", "It means have a dinner party.")
    s.build("黃 先生 琴日 冇 請客 啊 ？", "Mr Wong didn't have a dinner party yesterday, did he?")
    s.build("有 ！ 請 咗 喇 。", "Yes, he did!")
    s.explain("…嚟 in an answer stresses that this, and not what you thought, is what happened. To contradict 'you didn't…, "
              "did you?', say 有! and the verb with 咗: 有! 買咗喇 'yes I did!'",
              "This particle in an answer stresses: that is what I did, not what you thought.",
              "To contradict: have! And the verb with the suffix for done: yes, I did!")
    s.listen("有 ！ 買 咗 喇 。", "Yes, I did buy one.")
    s.explain(*ROLE)
    s.say("Say you went to the teahouse yesterday; you didn't see a movie.", "我 琴日 去 茶樓 飲 茶 " + LAI + " ， 冇 睇戲 。",
          "I went to the teahouse yesterday; I didn't see a movie.")
    s.say("He says you didn't see the doctor, did you? Say yes, you did!", "有 ！ 睇 咗 喇 。", "Yes, I did!")
    s.say("Ask how many apples he ate.", "食 咗 幾多 個 呀 ？", "How many did you eat?")
    s.say("Say four.", "食 咗 四 個 。", "I ate four.")
    s.say("Ask if he went swimming yesterday.", "你 琴日 有 冇 去 游水 呀 ？", "Did you go swimming yesterday?")
    s.say("Say yes, you did.", "有 ， 有 去 。", "Yes, I did.")
    s.character("請")
    out.append(s)

    # ---- Session 7: Say It in Cantonese -----------------------------------------------------------------------
    s = Session(c, 16, 7, "Yesterday and today",
                "Talk about what you and others did yesterday, and plan today.",
                ["Ask and answer about yesterday's activities.", "Say who someone went with, and contradict a wrong guess."],
                ["冇 + verb; 有冇 + verb?; verb + 咗.", "…嚟; 淨係; 得閒."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the classmate sitting next to you.",
              "Say it in Cantonese. You speak to the classmate sitting next to you, and they respond.")
    s.word("細路哥", "It means a child, or children.")
    s.say("Ask what they did yesterday.", "你 琴日 做 咩嘢 呀 ？", "What did you do yesterday?")
    s.say("They say they went to the movies with their wife.", "我 同 我 太太 去 睇戲 。", "I went to the movies with my wife.")
    s.say("Ask what movie they saw.", "睇 咗 齣 咩嘢 戲 呀 ？", "What movie did you see?")
    s.say("They say they forget the name.", "我 唔記得 叫做 咩名 。", "I forget the name.")
    s.say("Say you didn't go out yesterday; you stayed home watching television.", "我 琴日 冇 出街 ， 喺 屋企 睇電視 。",
          "I didn't go out yesterday; I stayed at home watching television.")
    s.say("Say you'd like to learn mahjong: could they teach you?", "我 想 學 打麻雀 ， 你 可 唔 可以 教 我 呀 ？",
          "I'd like to learn to play mahjong. Could you teach me?")
    s.say("They say sure: when are you free these days?", "得 。 你 呢排 幾時 得閒 呀 ？", "Sure. When are you free these days?")
    s.say("Ask if they went to Kowloon yesterday to see their girlfriend.", "你 琴日 有 冇 過海 探 你 女朋友 呀 ？",
          "Did you go to Kowloon yesterday to see your girlfriend?")
    s.say("They say no, they were very busy yesterday and didn't go.", "冇 ， 我 琴日 好 唔得閒 ， 冇 去 。",
          "No, I was very busy yesterday and didn't go.")
    s.say("Say you bought a nice-looking lighter at a department store.", "我 喺 公司 買 咗 個 好 靚 嘅 火機 。",
          "I bought a nice-looking lighter at a department store.")
    s.say("Say your son played ball yesterday: did theirs go?", "我 個 仔 琴日 打波 ， 你 個 仔 有 冇 去 呀 ？",
          "My son played ball yesterday. Did your son go?")
    s.say("They say no, he stayed home and read.", "冇 ， 佢 喺 屋企 睇 書 。", "No, he stayed home and read.")
    s.say("Say Miss Chan went to the movies with Mr Lee yesterday.", "陳 小姐 琴日 同 李 先生 去 睇戲 。",
          "Miss Chan went to the movies with Mr Lee yesterday.")
    s.say("Contradict: she didn't go with Mr Lee, she went with you!", "唔 係 ！ 佢 冇 同 李 先生 去 ， 佢 同 我 去 " + LAI + " 。",
          "Not so! She didn't go with Mr Lee, she went with me!")
    s.character("細路哥")
    out.append(s)
    return out
