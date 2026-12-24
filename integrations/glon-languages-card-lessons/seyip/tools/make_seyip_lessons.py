#!/usr/bin/env python3
"""Write the Seyip lesson bundles (GL-LANG-SEYIP-04).

All four lessons are built around the native speaker's approved recordings.
The lesson text lives here as data, and every card's
English narration follows the same rules:

  - introduce: "Listen to the new word." + the Seyip word (target-language
    segment: it plays the card's own recording, never synthesised speech)
    + "It means ... Say it aloud.";
  - recall, build, sentence recall: a generic instruction. It never says the
    Seyip answer, and never plays it;
  - listen: an instruction, the Seyip recording, then "reveal the text". It
    never says the English meaning before the learner reveals it;

Target-language segments are written "yue:<characters>" (the course's
language code). build_seyip_preview.py gives each the recording that the
card uses (native first, else the historical DLI clip). With no recording
the player drops the segment, so the narration still makes sense.

  make_seyip_lessons.py [--check]   (--check: fail if a bundle would change)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
BUNDLES = HERE / "web" / "bundles"
CAP = 495  # card-block values (nested block = 1, string = 2); the reader holds 512 cells. The
           # working FSI 25 lesson measures 495 by this count (505 in GL-LANG-SEYIP-02, which added 10)

N_RECALL = "en:Say the Taishanese for this meaning. Then reveal the answer to check."
N_SAY = "en:Say it in Taishanese. Then reveal the answer to check."
N_BUILD = "en:Put the words in order to make the sentence. Say it aloud, then check."
N_LISTEN = ["en:Listen, and work out the meaning.", None, "en:Listen again if you need to. Then reveal the text."]


def q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Lesson:
    def __init__(self, title: str, objective: str, narrated: bool = True):
        self.lines = [f"lesson-title: {q(title)}", f"lesson-objective: {q(objective)}", "cards: reduce ["]
        self.narrated = narrated
        self.values = 0

    def _card(self, kind: str, *args):
        parts = []
        for a in args:
            if isinstance(a, list):
                parts.append("[" + " ".join(q(x) for x in a) + "]")
                self.values += 1  # a nested block is one value in the card block
            else:
                parts.append(q(a))
                self.values += 2
        self.values += 1
        self.lines.append(f"  {kind} " + " ".join(parts))

    def narrate(self, *segs):
        if self.narrated:
            self.lines.append("  narrate [ " + " ".join(q(s) for s in segs) + " ]")

    def explain(self, text: str, *say):
        self._card("explain", text)
        if say:
            self.narrate(*("en:" + s for s in say))

    def word(self, chars, english, lex, audio, spoken, prompt=None, note=""):
        """introduce + recall for one new word, with the standard narration."""
        card_en = english + (" " + note if note else "")
        self._card("introduce", chars, card_en, lex, audio)
        self.narrate("en:Listen to the new word.", "yue:" + chars, "en:" + spoken + " Say it aloud.")
        self._card("recall", prompt or english, chars, card_en, audio)
        self.narrate(N_RECALL)

    def recall_word(self, prompt, chars, english, audio):
        self._card("recall", prompt, chars, english, audio)
        self.narrate(N_RECALL)

    def build(self, tokens, target, english, audio=""):
        self._card("build", tokens, target, english, audio)
        self.narrate(N_BUILD)

    def listen(self, target, english, audio):
        self._card("listen", target, english, audio)
        self.narrate(N_LISTEN[0], "yue:" + target, N_LISTEN[2])

    def say(self, prompt, target, english, audio=""):
        self._card("recall", prompt, target, english, audio)
        self.narrate(N_SAY)

    def text(self) -> str:
        if self.values > CAP:
            raise SystemExit(f"card block has {self.values} values, over the cap of {CAP}")
        return "\n".join(self.lines + ["]", ""])


WORDS_FIRST = ("New words first: listen and repeat, then recall each word before the sentences.",
               "First learn the words. Listen, repeat, then say each word from its meaning.")


def lesson1() -> Lesson:
    L = Lesson("Taishanese — Greetings and classroom exchange",
               "Greet someone, ask how they are and hold a short classroom exchange in Taishanese.")
    L.explain("Greet someone, ask how they are, and ask whether something is chalk.",
              "In this lesson you greet someone, ask how they are, and ask whether something is chalk.")
    L.explain(*WORDS_FIRST)
    L.word("早晨", "Good morning.", "w:ts-morning", "ts-dli-l04-morning", "It means good morning.",
           prompt="You meet someone in the morning. Greet them.")
    L.word("再見", "Goodbye; see you again.", "w:ts-goodbye", "ts-dli-l04-goodbye", "It means goodbye, or see you again.",
           prompt="Someone is leaving. Say goodbye.")
    L.word("好", "good; fine; all right; OK.", "w:ts-good", "", "It means good, fine, or all right.")
    L.word("好好", "fine; good.", "w:ts-good-good", "ts-dli-l05-fine", "It means fine, or very well.")
    L.word("咧嗎", "final particle (as in 好咧嗎？)", "w:ts-la-ma", "ts-dli-l05-la-ma",
           "It is a particle that ends a friendly question.")
    L.word("你", "you.", "w:ts-you", "ts-dli-l05-you", "It means you.")
    L.word("呢", "final particle (as in 你呢？, and you?)", "w:ts-ne", "ts-dli-l05-ne",
           "It is a particle that ends a question, as in: and you?")
    L.word("嗎", "final particle; question particle.", "w:ts-ma", "", "It is a question particle.")
    L.word("我", "I; me.", "w:ts-i", "", "It means I, or me.")
    L.word("唔", "not; negative prefix.", "w:ts-m", "", "It means not.")
    L.word("唔使", "need not; it is unnecessary.", "w:ts-m-soi", "ts-dli-l06-m-soi", "It means there is no need.")
    L.word("唔該", "thank you; excuse me; much obliged.", "w:ts-thank-you", "ts-dli-l06-thank-you",
           "It means thank you, or excuse me.")
    L.word("該枝", "this piece; this (with classifier chī)", "w:ts-this-piece", "ts-dli-l05-this-piece",
           "It means this one, for a stick-shaped thing such as chalk.")
    L.word("係", "is; are; am.", "w:ts-is", "ts-dli-l05-is", "It means is, are, or am.")
    L.word("係唔係", "is it? (A-唔-A question)", "w:ts-is-it", "", "It asks: is it, or is it not?")
    L.word("粉筆", "chalk.", "w:ts-chalk", "ts-dli-l05-chalk", "It means chalk.")
    L.explain("Build each complete expression from its parts.",
              "Now put the words together into complete sentences.")
    L.build(["好", "咧嗎"], "好咧嗎？", "How are you? / Are you well?", "ts-dli-l05-how-are-you")
    L.build(["好好", "你", "呢"], "好好，你呢？", "I am fine; and you?", "ts-dli-l05-fine-and-you")
    L.build(["你", "好", "嗎"], "你好嗎？", "How are you?", "ts-dli-l06-how-are-you")
    L.build(["我", "好好"], "我好好。", "I am fine.", "ts-dli-l06-im-fine")
    L.build(["唔使", "唔該"], "唔使唔該", "You're welcome; there is no need for thanks.", "ts-dli-l06-youre-welcome")
    L.build(["該枝", "係唔係", "粉筆"], "該枝係唔係粉筆？", "Is this chalk?", "ts-dli-l05-chalk-question")
    L.build(["係", "該枝", "係", "粉筆"], "係，該枝係粉筆。", "Yes, this is chalk.", "ts-dli-l05-chalk-answer")
    L.explain("Listening: hear each sentence, work out what it means, then reveal the text.",
              "Listening practice. Hear each sentence and work out what it means before you reveal the text.")
    L.listen("你好嗎？", "How are you?", "ts-dli-l06-how-are-you")
    L.listen("唔使唔該", "You're welcome; there is no need for thanks.", "ts-dli-l06-youre-welcome")
    L.listen("該枝係唔係粉筆？", "Is this chalk?", "ts-dli-l05-chalk-question")
    L.listen("係，該枝係粉筆。", "Yes, this is chalk.", "ts-dli-l05-chalk-answer")
    L.listen("好好，你呢？", "I am fine; and you?", "ts-dli-l05-fine-and-you")
    L.explain("係 = is/are; 唔係 = is not; 係唔係 = is it? (A-唔-A question); 該枝 = this piece; 粉筆 = chalk.",
              "For a yes or no question, put not between two copies of the verb, like is, not, is.",
              "To answer yes, repeat the verb.")
    L.explain("Both 好咧嗎？ and 你好嗎？ ask how someone is. Reply 好好。 or 我好好。 唔係 = is not.")
    L.say("Ask if this piece is chalk.", "該枝係唔係粉筆？", "Is this chalk?", "ts-dli-l05-chalk-question")
    L.say("Say that yes, this piece is chalk.", "係，該枝係粉筆。", "Yes, this is chalk.", "ts-dli-l05-chalk-answer")
    L.explain("Role-play: you meet a neighbour in the morning. Say each turn aloud before revealing it.",
              "Role-play. Say each turn aloud, then reveal the answer to check.")
    L.say("Greet your neighbour in the morning.", "早晨", "Good morning.", "ts-dli-l04-morning")
    L.say("Ask how they are.", "好咧嗎？", "How are you? / Are you well?", "ts-dli-l05-how-are-you")
    L.say("Say you are fine and ask about them.", "好好，你呢？", "I am fine; and you?", "ts-dli-l05-fine-and-you")
    L.say("Say you are fine.", "我好好。", "I am fine.", "ts-dli-l06-im-fine")
    L.say("Thank them.", "唔該", "Thank you; excuse me.", "ts-dli-l06-thank-you")
    L.say("Say there is no need for thanks.", "唔使唔該", "You're welcome; there is no need for thanks.", "ts-dli-l06-youre-welcome")
    L.say("Say goodbye.", "再見", "Goodbye; see you again.", "ts-dli-l04-goodbye")
    return L


def lesson2() -> Lesson:
    L = Lesson("Seyip (Taishanese) — What is this?",
               "Ask what something is, point to this, that and which, and name a book, a pen and a notebook.")
    L.explain("Ask what something is, and name a book, a pen and a notebook.",
              "In this lesson you ask what something is, and name a book, a pen and a notebook.")
    L.explain(*WORDS_FIRST)
    L.word("該乃", "this; these.", "w:ts-this", "", "It means this, or these.")
    L.word("嚀乃", "that; those.", "w:ts-that", "", "It means that, or those.")
    L.word("乃乃", "which?", "w:ts-which", "", "It means which one?")
    L.word("乜野", "what?", "w:ts-what", "", "It means what?")
    L.word("書", "book.", "w:ts-book", "", "It means book.")
    L.word("筆", "pen.", "w:ts-pen", "", "It means pen.")
    L.word("簿", "notebook; exercise book.", "w:ts-notebook", "", "It means notebook, or exercise book.")
    L.explain("From Lesson 1: 係 = is; 係唔係 = is it?",
              "Two words from Lesson 1 come back now. Say each one from its meaning.")
    L.recall_word("is; are; am.", "係", "is; are; am.", "ts-dli-l05-is")
    L.recall_word("is it? (A-唔-A question)", "係唔係", "is it? (A-唔-A question)", "")
    L.explain("Build each sentence from its words. The native-speaker recordings of these sentences "
              "are still to come: check your answer by reading it.",
              "Now build sentences from the words you know.",
              "The sentence recordings are still to come, so check your answer by reading it.")
    L.build(["該乃", "係", "乜野"], "該乃係乜野？", "What is this?")
    L.build(["該乃", "係", "書"], "該乃係書。", "This is a book.")
    L.build(["嚀乃", "係", "乜野"], "嚀乃係乜野？", "What is that?")
    L.build(["嚀乃", "係", "筆"], "嚀乃係筆。", "That is a pen.")
    L.build(["嚀乃", "係", "簿"], "嚀乃係簿。", "That is a notebook.")
    L.build(["乃乃", "係", "書"], "乃乃係書？", "Which one is the book?")
    L.explain("該乃 = this; 嚀乃 = that; 乃乃 = which? The question word stays where the answer goes: "
              "該乃係乜野？ → 該乃係書。",
              "The question word goes where the answer will go. Swap it for the thing you name.")
    L.explain("Listening: hear each word, work out what it means, then reveal the text.",
              "Listening practice. Hear each word and work out what it means before you reveal the text.")
    L.listen("筆", "pen.", "")
    L.listen("乜野", "what?", "")
    L.listen("簿", "notebook; exercise book.", "")
    L.listen("嚀乃", "that; those.", "")
    L.listen("書", "book.", "")
    L.listen("該枝係唔係粉筆？", "Is this chalk?", "ts-dli-l05-chalk-question")
    L.say("Say that that is a notebook.", "嚀乃係簿。", "That is a notebook.")
    L.say("Ask which one is the book.", "乃乃係書？", "Which one is the book?")
    L.say("Say that this is a book.", "該乃係書。", "This is a book.")
    L.explain("Role-play: a classmate shows you things on the desk. Say each turn aloud before revealing it.",
              "Role-play. Say each turn aloud, then reveal the answer to check.")
    L.say("Greet your classmate in the morning.", "早晨", "Good morning.", "ts-dli-l04-morning")
    L.say("Ask what this is.", "該乃係乜野？", "What is this?")
    L.say("Say that it is a book.", "該乃係書。", "This is a book.")
    L.say("Ask what that is.", "嚀乃係乜野？", "What is that?")
    L.say("Say that it is a pen.", "嚀乃係筆。", "That is a pen.")
    L.say("Thank your classmate.", "唔該", "Thank you.", "ts-dli-l06-thank-you")
    L.say("Say goodbye.", "再見", "Goodbye; see you again.", "ts-dli-l04-goodbye")
    return L


def lesson3() -> Lesson:
    L = Lesson("Seyip (Taishanese) — More classroom things",
               "Name a chair, paper, a table and a magazine, ask which one, and say see you tomorrow.")
    L.explain("Name more things in a classroom, ask which one, and say see you tomorrow.",
              "In this lesson you name more things in a classroom, ask which one, and say see you tomorrow.")
    L.explain(*WORDS_FIRST)
    L.word("椅", "chair.", "w:ts-chair", "", "It means chair.")
    L.word("紙", "paper.", "w:ts-paper", "", "It means paper.")
    L.word("枱", "table; desk.", "w:ts-table", "", "It means table, or desk.")
    L.word("畫報", "magazine.", "w:ts-magazine", "", "It means magazine.")
    L.word("天早", "tomorrow.", "w:ts-tomorrow", "", "It means tomorrow.")
    L.word("見", "to see.", "w:ts-see", "", "It means to see.")
    L.explain("Build each complete sentence from its parts.",
              "Now put the words together into complete sentences.")
    L.build(["乃乃", "係", "紙"], "乃乃係紙？", "Which one is the paper?")
    L.build(["嚀乃", "係", "紙"], "嚀乃係紙。", "That one is the paper.")
    L.build(["該乃", "係", "椅"], "該乃係椅。", "This is a chair.")
    L.build(["天早", "見"], "天早見。", "See you tomorrow.")
    L.explain("Listening: hear each sentence, work out what it means, then reveal the text.",
              "Listening practice. Hear each sentence and work out what it means before you reveal the text.")
    L.listen("嚀乃係紙。", "That one is the paper.", "")
    L.listen("乃乃係枱？", "Which one is the table?", "")
    L.listen("該乃係畫報。", "This is a magazine.", "")
    L.say("Ask which one is the table.", "乃乃係枱？", "Which one is the table?")
    L.say("Say that this one is the table.", "該乃係枱。", "This is the table.")
    L.say("Say that this is a magazine.", "該乃係畫報。", "This is a magazine.")
    L.explain("Role-play: you look for things in the classroom. Say each turn aloud before revealing it.",
              "Role-play. Say each turn aloud, then reveal the answer to check.")
    L.say("Greet your classmate in the morning.", "早晨", "Good morning.", "ts-dli-l04-morning")
    L.say("Ask which one is the paper.", "乃乃係紙？", "Which one is the paper?")
    L.say("Say that that one is the paper.", "嚀乃係紙。", "That one is the paper.")
    L.say("Thank your classmate.", "唔該", "Thank you.", "ts-dli-l06-thank-you")
    L.say("Say see you tomorrow.", "天早見。", "See you tomorrow.")
    return L


def lesson4() -> Lesson:
    """The GL-LANG-SEYIP-02 Lesson 3, unchanged in content, now narrated card by card."""
    L = Lesson("Seyip (Taishanese) — School and classroom",
               "Ask whether a place has something, answer yes or no, and name the parts of a school, classroom and house.")
    L.explain("Ask whether a school, a classroom or a house has something, and answer yes or no.",
              "In this lesson you ask whether a school, a classroom or a house has something, and answer yes or no.")
    L.explain(*WORDS_FIRST)
    for chars, en, lex, spoken in (
            ("該一間", "this one (a building or room)", "w:ts-this-room", "It means this one, for a building or a room."),
            ("嚀一間", "that one (a building or room)", "w:ts-that-room", "It means that one, for a building or a room."),
            ("學校", "school", "w:ts-school", "It means school."),
            ("班房", "classroom", "w:ts-classroom", "It means classroom."),
            ("先生", "teacher; Mr.; sir", "w:ts-teacher", "It means teacher, or sir."),
            ("學生", "student", "w:ts-student", "It means student."),
            ("黑板", "blackboard", "w:ts-blackboard", "It means blackboard."),
            ("屋", "house; home", "w:ts-house", "It means house, or home."),
            ("窗", "window", "w:ts-window", "It means window."),
            ("門", "door", "w:ts-door", "It means door."),
            ("有", "to have; there is", "w:ts-have", "It means to have, or there is."),
            ("冇", "to have not; there isn't", "w:ts-have-not", "It means to have not, or there isn't."),
            ("有冇", "have or not? (yes-or-no question)", "w:ts-have-or-not", "It asks: is there, or is there not?"),
            ("呀", "final particle (soft question)", "w:ts-a", "It is a particle that softens a question.")):
        L.word(chars, en, lex, "", spoken)
    L.explain("Build each complete sentence from its parts.",
              "Now put the words together into complete sentences.")
    L.build(["該一間", "係唔係", "學校"], "該一間係唔係學校？", "Is this one a school?")
    L.build(["係", "該一間", "係", "學校"], "係，該一間係學校。", "Yes, this one is a school.")
    L.build(["嚀一間", "學校", "有冇", "班房", "呀"], "嚀一間學校有冇班房呀？", "Does that school have classrooms?")
    L.build(["有", "嚀一間", "學校", "有", "班房"], "有，嚀一間學校有班房。", "Yes, that school has classrooms.")
    L.build(["該一間", "班房", "有冇", "先生", "呀"], "該一間班房有冇先生呀？", "Is there a teacher in this classroom?")
    L.build(["冇", "嚀一間", "班房", "冇", "先生"], "冇，嚀一間班房冇先生。", "No, that classroom has no teacher.")
    L.build(["嚀一間", "屋", "有", "門", "嗎"], "嚀一間屋有門嗎？", "Does that house have a door?")
    L.build(["有", "該一間", "屋", "有", "門"], "有，該一間屋有門。", "Yes, this house has a door.")
    L.explain("Listening: hear each sentence, work out what it means, then reveal the text.",
              "Listening practice. Hear each sentence and work out what it means before you reveal the text.")
    L.listen("嚀一間學校有冇班房呀？", "Does that school have classrooms?", "")
    L.listen("冇，嚀一間班房冇先生。", "No, that classroom has no teacher.", "")
    L.explain("有冇 + thing = is there…? Answer 有 (yes) or 冇 (no), then repeat the sentence.",
              "To ask whether something is there, say have, not have, then the thing.",
              "Answer with have for yes, or have not for no, and then say the whole sentence.")
    L.say("Ask whether that classroom has a blackboard.", "嚀一間班房有冇黑板呢？", "Does that classroom have a blackboard?")
    L.say("Say yes, this classroom has a blackboard.", "有，該一間班房有黑板。", "Yes, this classroom has a blackboard.")
    L.say("Ask whether this house has windows.", "該一間屋有窗嗎？", "Does this house have windows?")
    L.say("Say no, that house has no windows.", "冇，嚀一間屋冇窗。", "No, that house has no windows.")
    L.explain("Role-play: a visitor asks you about the school. Say each turn aloud before revealing it.",
              "Role-play. Say each turn aloud, then reveal the answer to check.")
    L.say("Ask how the visitor is.", "你好嗎？", "How are you?", "ts-dli-l06-how-are-you")
    L.say("Answer that you are fine.", "我好好。", "I am fine.", "ts-dli-l06-im-fine")
    L.say("Ask whether this one is a school.", "該一間係唔係學校？", "Is this one a school?")
    L.say("Say yes, this one is a school.", "係，該一間係學校。", "Yes, this one is a school.")
    L.say("Ask whether this classroom has a teacher.", "該一間班房有冇先生呀？", "Is there a teacher in this classroom?")
    L.say("Say no, that classroom has no teacher.", "冇，嚀一間班房冇先生。", "No, that classroom has no teacher.")
    L.say("Thank the visitor.", "唔該", "Thank you.", "ts-dli-l06-thank-you")
    L.say("Reply that there is no need for thanks.", "唔使唔該", "You're welcome; there is no need for thanks.", "ts-dli-l06-youre-welcome")
    return L


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    out = {"taishanese-dli-01": lesson1(), "taishanese-dli-02": lesson2(), "taishanese-dli-03": lesson3(),
           "taishanese-dli-04": lesson4()}
    stale = []
    for name, L in out.items():
        path = BUNDLES / (name + ".glon")
        text = L.text()
        if a.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8")
        print(f"{name}: {sum(1 for l in L.lines if l.startswith('  ') and not l.startswith('  narrate'))} cards, "
              f"{L.values} card-block values")
    if stale:
        print("stale:", ", ".join(stale))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
