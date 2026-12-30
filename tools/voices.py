"""Speaks every line in the game. python voices.py MODEL_DIR client/assets/voice [name ...]

Needs ffmpeg, `pip install sherpa-onnx scipy pyworld setuptools`, and in
MODEL_DIR these two, unpacked, from the sherpa-onnx releases on GitHub:
  sherpa-onnx-supertonic-tts-int8-2026-03-06   speaks (Supertonic, by Supertone)
  sherpa-onnx-whisper-small.en                 listens, to throw out bad takes
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

#        voice pace  pitch  (a pitch far from 1 sounds processed)
CAST = {
    'croc': (6, 1.00, .93),
    'crow': (9, 1.12, 1.0),
    'hare': (1, 1.10, 1.10),
    'bear': (7, .94, .86),
    'toad': (4, .98, .90),
    'cat': (8, .98, .92),
    'fox': (5, .97, .96),
}
# How fast people say it, compared to their usual pace.
MOOD = {'hurry': 1.08, 'laugh': 1.05, 'trust': .95, 'ouch': 1.04, 'allin': .97, 'fall': 1.0}
TAKES = 4

# On the wheel, in this order, then two the game uses by itself.
WHAT = ['bluff', 'nice', 'hurry', 'laugh', 'ouch', 'trust', 'cheers', 'self', 'allin', 'fall']

# English is spoken; the Chinese is a subtitle.
LINES = {
    # Deals the cards, and is the only one at the table who never wants to win.
    'fox': {
        'start': [("Good evening. Shuffle up and deal.", "晚上好。洗牌，发牌。"),
                  ("Welcome. I deal. You suffer.", "欢迎。我负责发牌，你们负责受苦。"),
                  ("Seats, please. The cards are getting lonely.", "请入座。牌都等得寂寞了。")],
        'thanks': [("Much obliged.", "多谢。"),
                   ("Thank you. The cubs will eat tonight.", "谢谢。今晚小狐狸们有饭吃了。"),
                   ("Very generous. It changes nothing.", "真大方。不过牌不会因此变好。"),
                   ("Thank you. I saw nothing.", "谢谢。我什么都没看见。"),
                   ("How kind. I shall remember your face.", "真客气，我会记住你这张脸的。")],
        'allin': [("All in. Nobody breathe.", "全下。都别喘气。"),
                  ("All in. My favourite words.", "全下。我最爱听的两个字。"),
                  ("We have an all in, ladies and gentlemen.", "女士们先生们，有人全下了。")],
        'up': [("Blinds are up. Courage, please.", "盲注上涨。请拿出点勇气。"),
               ("The blinds go up. So does my heart rate.", "盲注涨了，我的心跳也涨了。")],
        'bye': [("The house thanks you for your donation.", "本店感谢您的捐款。"),
                ("Mind the step.", "小心台阶。"),
                ("One fewer to deal to.", "又少发一家。")],
    },
    'croc': {
        'bluff': [("You call that a bluff? My grandmother bluffs better, and she's a handbag.", "你管这叫诈唬？我奶奶都比你会演，她现在是个手提包。"),
                  ("I smell a bluff. I got a very long nose.", "我闻到诈唬的味道了。我鼻子可长着呢。"),
                  ("You're lying. I seen better poker faces on a pizza.", "你在撒谎。披萨上的脸都比你会装。")],
        'nice': [("Nice hand. Be a shame if something happened to it.", "好牌。要是出点什么意外，就可惜了。"),
                 ("Beautiful. I almost shed a tear. A real one.", "漂亮。我差点流泪，不是鳄鱼的那种。"),
                 ("Respect. Now sleep with one eye open.", "佩服。今晚睡觉记得睁一只眼。")],
        'hurry': [("Take your time. I got all night. You don't.", "慢慢来，我有一整晚。你可没有。"),
                  ("I shed my skin faster than this!", "我蜕皮都比你快！"),
                  ("Tick tock. The river's getting cold.", "滴答滴答，河牌都凉了。")],
        'laugh': [("Heh heh heh. Oh, that's delicious.", "嘿嘿嘿，真是美味。"),
                  ("Ha! Ha ha! Somebody call this guy a doctor!", "哈！哈哈！快给这位叫个大夫！"),
                  ("Heh. I'm smiling. I'm always smiling.", "嘿。我在笑。我一直都在笑。")],
        'ouch': [("Ay! Right in the wallet!", "哎哟！正中钱包！"),
                 ("You hurt me. I remember people who hurt me.", "你伤到我了。伤过我的人，我都记得。"),
                 ("That one hurt. And I got thick skin.", "这下疼了。我皮可厚着呢。")],
        'trust': [("Trust me. Would these teeth lie to you?", "相信我。这口牙会骗你吗？"),
                  ("On my mother's nest, I got nothing.", "我拿我妈的窝发誓，我啥都没有。"),
                  ("Fold, my friend. I say this with love.", "弃牌吧朋友，我是出于爱才说的。")],
        'cheers': [("Salute! To the family.", "干杯！敬家族。"),
                   ("Drink up. It might be your last.", "喝吧，说不定是最后一杯。"),
                   ("To absent friends. They knew too much.", "敬不在场的朋友们。他们知道得太多了。")],
        'self': [("It's not gambling. It's fund raising.", "这不叫赌博，这叫筹款。"),
                 ("Smell that? Cuban. Like my lawyer.", "闻到没？古巴货。跟我律师一样。"),
                 ("Nobody leaves the table. It's a figure of speech. Mostly.", "谁也别想离桌。打个比方。大概吧。")],
        'allin': [("Everything. The whole swamp.", "全押。整片沼泽都押上。"), ("All in. I'm making you an offer.", "全下。我给你开个价。")],
        'fall': [("You'll hear from my lawyer!", "等着收我的律师函吧！"), ("Not the pinstripes!", "别毁了我的条纹西装！")],
    },
    'crow': {
        'bluff': [("Your pupils widened by one millimetre. You have nothing.", "你的瞳孔放大了一毫米。你什么都没有。"),
                  ("Elementary. You are bluffing. Badly.", "很简单，你在诈唬，而且很拙劣。"),
                  ("I've seen this lie before. It was better dressed.", "这种谎我见过。那个还体面些。")],
        'nice': [("Well played. I shall write it down.", "打得好。我要记下来。"),
                 ("Impressive. Statistically unlikely, but impressive.", "厉害。概率上不太可能，但厉害。"),
                 ("Fine hand. I had deduced it, naturally.", "好牌。当然，我早就推理出来了。")],
        'hurry': [("I have solved murders in less time.", "我破一桩命案都没这么久。"),
                  ("Do wake me when something happens.", "有动静了再叫醒我。"),
                  ("The suspect is stalling.", "嫌疑人正在拖延时间。")],
        'laugh': [("Ha. Ha. Ha. How droll.", "哈。哈。哈。真滑稽。"),
                  ("Oh, that is going in the notebook.", "哦，这个得记进本子里。"),
                  ("Caw! Excuse me. I meant: ha.", "嘎！失礼了。我是说：哈。")],
        'ouch': [("An unfortunate turn of evidence.", "证据朝着不幸的方向发展了。"),
                 ("I'd rather not discuss it.", "我不想谈这件事。"),
                 ("I blame the lighting.", "都怪灯光。")],
        'trust': [("I am a detective. I never lie. Professionally.", "我是侦探，从不说谎。工作上不说。"),
                  ("Fold. The facts are against you.", "弃牌吧，事实对你不利。"),
                  ("You may trust me. Most people regret not doing so.", "你可以相信我。没信的人大多后悔了。")],
        'cheers': [("To the truth. May it stay hidden.", "敬真相。愿它永不见天日。"),
                   ("Your health. While it lasts.", "祝你健康，趁它还在。"),
                   ("To crime. It pays my rent.", "敬犯罪，它替我付房租。")],
        'self': [("It was raining that night. It's always raining.", "那晚下着雨。总是在下雨。"),
                 ("The butler did it. He always folds too early.", "是管家干的。他总是弃牌太早。"),
                 ("Is that a shiny thing? No. Focus, Quill.", "那是亮晶晶的东西吗？不。专心，羽先生。")],
        'allin': [("Case closed. All in.", "结案。全下。"), ("I am staking my reputation. And everything else.", "我押上我的名声，还有其他一切。")],
        'fall': [("I did not foresee thiiis!", "这我可没料到！"), ("Curious! There's a door in the floor!", "有意思！地板上居然有门！")],
    },
    'hare': {
        'bluff': [("Aw, honey. That's the cutest little lie I ever saw.", "哎哟亲爱的，这是我见过最可爱的小谎话。"),
                  ("Bless your heart. You've got nothing, sugar.", "上帝保佑你，你啥都没有，小甜心。"),
                  ("Is that your bluffing face? It's adorable!", "这就是你的诈唬脸？太可爱了！")],
        'nice': [("Oh, well done! I hate you.", "哎呀，打得真好！我恨你。"),
                 ("Lovely hand, sweetheart. Enjoy it while it lasts.", "好牌，宝贝。趁现在好好享受。"),
                 ("Look at you! All grown up and robbing people.", "瞧瞧你！长大了，会抢钱了。")],
        'hurry': [("Sweetie, I've raised three litters while you were thinking.", "宝贝，你想这会儿，我都养大三窝了。"),
                  ("Hop to it, darling!", "蹦快点，亲爱的！"),
                  ("Did you fall asleep? That's precious.", "你睡着了吗？真可爱。")],
        'laugh': [("Tee hee hee! Oh, I'm awful.", "嘻嘻嘻！哎呀我真坏。"),
                  ("Ha ha ha! Do it again, do it again!", "哈哈哈！再来一次，再来一次！"),
                  ("Oh, that tickles my whiskers!", "笑得我胡子都痒了！")],
        'ouch': [("Well, shoot!", "哎呀，真糟！"),
                 ("That was not very nice. I liked those chips.", "这可不太友好。我很喜欢那些筹码的。"),
                 ("I'm not crying. It's hay fever.", "我没哭，是花粉过敏。")],
        'trust': [("Would this face lie to you?", "这张脸会骗你吗？"),
                  ("Just call, sugar. What's the worst that could happen?", "跟吧小甜心，还能坏到哪去？"),
                  ("I promise I'm harmless. Ask my last four husbands.", "我保证我人畜无害。不信问我前四任丈夫。")],
        'cheers': [("Cheers, darlings! Carrot juice. Mostly gin.", "干杯，亲爱的们！胡萝卜汁，大部分是金酒。"),
                   ("Bottoms up, buttercup!", "一口闷，小可爱！"),
                   ("To love! And to alimony!", "敬爱情！也敬赡养费！")],
        'self': [("Lucky rabbit's foot? Honey, I've got four.", "幸运兔脚？亲爱的，我有四只呢。"),
                 ("Mwah! That's for luck. You'll need it.", "么么！给你点好运，你会需要的。"),
                 ("I only gamble on days that end in Y.", "我只在星期几的日子里赌。")],
        'allin': [("All of it, sugar! Every last carrot!", "全押，小甜心！一根胡萝卜都不留！"), ("Oh, what the heck. All in!", "哎，管他呢。全下！")],
        'fall': [("Oh, fiddlesticks!", "哎呀，要命！"), ("Down the rabbit hoooole!", "掉进兔子洞啦——！")],
    },
    'bear': {
        'bluff': [("You bluffing. Or not. Is one of those.", "你在诈唬。或者没有。反正二选一。"),
                  ("Bruno thinks... you lie. Bruno will call.", "布鲁诺觉得……你在骗人。布鲁诺要跟。"),
                  ("That face. I punched a face like that once.", "这张脸，我以前揍过一张差不多的。")],
        'nice': [("Good cards. Pretty colours.", "好牌。颜色真好看。"),
                 ("You win. Bruno is happy for you. Bruno is not happy.", "你赢了。布鲁诺替你高兴。布鲁诺不高兴。"),
                 ("Nice! Do you want a hug?", "漂亮！要抱抱吗？")],
        'hurry': [("I am going to hibernate.", "我要冬眠了。"),
                  ("Is it my turn? Is it my turn now?", "轮到我了吗？现在轮到我了吗？"),
                  ("Play card. Or eat card. Decide.", "出牌，或者吃牌，选一个。")],
        'laugh': [("Ho ho ho! Funny. What happened?", "嚯嚯嚯！好笑。刚才怎么了？"),
                  ("Ha! Ha! Ha! My ribs. Ow.", "哈！哈！哈！我的肋骨。哎哟。"),
                  ("Bruno gets it! No. No, wait. Ha! Now I get it.", "布鲁诺懂了！不。等等。哈！现在懂了。")],
        'ouch': [("I've been hit harder. By smaller men.", "我挨过更重的，打我的人还更小。"),
                 ("Ow. My feelings.", "哎哟，我的心。"),
                 ("That was my honey money.", "那是我买蜂蜜的钱。")],
        'trust': [("Bruno cannot lie. Bruno tried. Got headache.", "布鲁诺不会说谎。试过，头疼。"),
                  ("I have good cards. Or bad. I have cards.", "我有好牌。或者烂牌。反正我有牌。"),
                  ("Fold, please. I say please.", "请弃牌。我说了请。")],
        'cheers': [("Cheers! Is this honey? This is not honey.", "干杯！这是蜂蜜吗？这不是蜂蜜。"),
                   ("Drink! For strong bones!", "喝！强健骨骼！"),
                   ("To friends! You are friends, yes?", "敬朋友！你们是朋友，对吧？")],
        'self': [("Bruno smash! Sorry. Sorry, table.", "布鲁诺砸！对不起，对不起，桌子。"),
                 ("In the ring, I was undefeated. Once.", "在拳台上，我不败。就那一次。"),
                 ("I call. What did I call?", "我跟。我跟了啥？")],
        'allin': [("All the chips! Go! Be free!", "所有筹码！去吧！自由了！"), ("Bruno pushes everything. Is easier than counting.", "布鲁诺全推出去，比数数简单。")],
        'fall': [("Goodbye, tablllle!", "再见了，桌子——！"), ("Why is there a hoooole?", "为什么这里有个洞——？")],
    },
    'toad': {
        'bluff': [("Darling, please. I invented that lie.", "亲爱的，拜托，这个谎是我发明的。"),
                  ("You bluff like a poor person.", "你诈唬起来像个穷人。"),
                  ("I have worn hats more honest than you.", "我戴过的帽子都比你诚实。")],
        'nice': [("How charming. The help is winning.", "真迷人，下人都赢钱了。"),
                 ("Bravo. I shall have you thrown out.", "真棒。我会叫人把你扔出去。"),
                 ("Exquisite, darling. Simply disgusting.", "精妙绝伦，亲爱的。简直恶心。")],
        'hurry': [("I am not getting any younger. Nor are these pearls.", "我不会越等越年轻，这串珍珠也不会。"),
                  ("Do hurry. I have a building to inherit.", "快点，我还有一栋楼要继承。"),
                  ("I have outlived husbands faster than this.", "我熬死丈夫都没这么久。")],
        'laugh': [("Oh ho ho ho! Peasants.", "哦呵呵呵！乡巴佬。"),
                  ("Ha! I have not laughed so since the funeral.", "哈！自从那场葬礼，我还没这么笑过。"),
                  ("Ribbit. Oh! Do forgive me.", "呱。哎呀！请原谅。")],
        'ouch': [("My nerves! My salts! My money!", "我的神经！我的嗅盐！我的钱！"),
                 ("I have never been so insulted. Today.", "我从没受过这种侮辱。今天头一回。"),
                 ("Fetch my fainting couch.", "快把我的晕倒专用沙发搬来。")],
        'trust': [("Would a lady lie? Constantly, darling.", "淑女会说谎吗？天天都说，亲爱的。"),
                  ("Trust me, as my late husbands did.", "相信我吧，就像我那些已故的丈夫一样。"),
                  ("Fold, dear. It will bring out your eyes.", "弃牌吧，亲爱的，这样更衬你的眼睛。")],
        'cheers': [("To me!", "敬我自己！"),
                   ("Chin chin. I have several.", "干杯。下巴我有好几层。"),
                   ("Drink, darlings. I own the bar. Possibly.", "喝吧亲爱的，这酒吧是我的。大概。")],
        'self': [("These pearls? A gift. From somebody's estate.", "这串珍珠？礼物，从别人遗产里来的。"),
                 ("One was a great beauty once. In the pond.", "想当年我也是个大美人，在池塘里。"),
                 ("A fly! Oh. No. How embarrassing.", "苍蝇！哦，不是。真尴尬。")],
        'allin': [("All of it. It's only money, and it's mostly stolen.", "全押。不过是钱而已，多半还是偷来的。"), ("Everything, darling. Even the hat.", "全部，亲爱的，连帽子一起。")],
        'fall': [("Mind the peeearls!", "小心我的珍珠——！"), ("I shall sue the flooooor!", "我要起诉这块地板——！")],
    },
    'cat': {
        'bluff': [("I dealt cards for nine lives. You're bluffing.", "我发了九辈子的牌。你在诈唬。"),
                  ("Yeah. And I'm a dog person.", "是啊，那我还喜欢狗呢。"),
                  ("Kid, I've coughed up better bluffs than that.", "小子，我吐出来的毛球都比你这诈唬强。")],
        'nice': [("Nice hand. Shame about the rest of you.", "手牌不错，可惜人不行。"),
                 ("Not bad. Don't let it go to your head.", "还行，别太得意。"),
                 ("Huh. Guess the deck likes somebody.", "哼，看来这副牌喜欢你。")],
        'hurry': [("I've had naps shorter than this. Not many.", "我打的盹都比这短。不多见。"),
                  ("Any day now. I've got seven lives left.", "快点吧，我只剩七条命了。"),
                  ("Play, or I'm knocking your glass off the table.", "快出，不然我把你杯子推下桌。")],
        'laugh': [("Heh. That's the funniest thing I've seen since the fire.", "嘿，火灾之后我就没见过这么好笑的事。"),
                  ("Ha ha. Don't make me purr.", "哈哈，别逗得我打呼噜。"),
                  ("Heh heh. I'd laugh harder, but my lungs quit.", "嘿嘿。我也想大笑，可惜肺辞职了。")],
        'ouch': [("There goes another life.", "又少一条命。"),
                 ("Story of my lives.", "我这几辈子都这样。"),
                 ("I'll be fine. I always land on my feet.", "没事，我总能四脚着地。")],
        'trust': [("Would I lie? I used to work here.", "我会骗你吗？我以前在这儿上班的。"),
                  ("Trust me. Curiosity never hurt anybody.", "相信我，好奇心从来没害死过谁。"),
                  ("Walk away, kid. I didn't.", "走吧小子。我当年就没走。")],
        'cheers': [("Here's to bad decisions.", "敬糟糕的决定。"),
                   ("Cheers. It's milk. Don't tell anyone.", "干杯。这是牛奶，别说出去。"),
                   ("To the house. Oh, right. There isn't one.", "敬庄家。哦对，这儿没有庄家。")],
        'self': [("Watch the paws. No, the other paw.", "看好我的爪子。不，另一只。"),
                 ("They fired me for dealing seconds. And sleeping. Mostly sleeping.", "他们因为我发二张牌开除了我。还有睡觉。主要是睡觉。"),
                 ("I'm not lucky. I'm just hard to kill.", "我不是运气好，我只是难杀。")],
        'allin': [("All in. What's one more life?", "全下。不就再搭一条命吗？"), ("Push it all. I was getting bored.", "全推了，我都快无聊死了。")],
        'fall': [("Not agaaain!", "又来——！"), ("Eight to gooooo!", "还剩八条命——！")],
    },
}

SR = 44100
rng = np.random.default_rng(3)


def speaker(models):
    import sherpa_onnx as so
    d = str(models / 'sherpa-onnx-supertonic-tts-int8-2026-03-06') + '/'
    m = so.OfflineTtsSupertonicModelConfig(
        duration_predictor=d + 'duration_predictor.int8.onnx', text_encoder=d + 'text_encoder.int8.onnx',
        vector_estimator=d + 'vector_estimator.int8.onnx', vocoder=d + 'vocoder.int8.onnx',
        tts_json=d + 'tts.json', unicode_indexer=d + 'unicode_indexer.bin', voice_style=d + 'voice.bin')
    tts = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(supertonic=m, num_threads=2)))

    def say(text, voice, speed):
        g = so.GenerationConfig()
        g.sid, g.speed, g.num_steps, g.extra = voice, speed, 16, {'lang': 'en'}
        a = tts.generate(text, g)
        return np.array(a.samples), a.sample_rate
    return say


def listener(models):
    import sherpa_onnx as so
    d = str(models / 'sherpa-onnx-whisper-small.en') + '/small.en-'
    r = so.OfflineRecognizer.from_whisper(encoder=d + 'encoder.int8.onnx', decoder=d + 'decoder.int8.onnx', tokens=d + 'tokens.txt', num_threads=2)

    def hear(x, sr):
        s = r.create_stream()
        s.accept_waveform(sr, x.astype(np.float32))
        r.decode_stream(s)
        return s.result.text
    return hear


def words(t):
    return re.sub(r"[^a-z ]", '', t.lower().replace('-', ' ')).split()


def wrong(want, got):
    """Share of the words that were not understood."""
    a, b = words(want), words(got)
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[-1] / max(1, len(a))


def life(x, sr):
    """How much the melody moves, in semitones. Flat is what sounds like a machine."""
    import pyworld
    f, _ = pyworld.dio(x.astype(np.float64), sr)
    f = 12 * np.log2(f[f > 0])
    return float(np.percentile(f, 92) - np.percentile(f, 8)) if len(f) > 9 else 0.0


def trim(x, sr):
    e = np.convolve(np.abs(x), np.ones(sr // 100) / (sr // 100), 'same')
    on = np.flatnonzero(e > e.max() * .02)
    return x[max(0, on[0] - sr // 50):on[-1] + sr // 20]


def perform(say, hear, text, voice, speed):
    """Several takes, keeping the liveliest of those that can be understood.
    Sentences are spoken one by one: each starts afresh, with a breath between."""
    out, sure = [], 0
    parts = [p for p in re.split(r'(?<=[.!?])\s+', text) if p]
    # Very short ones run on from the last; alone they come out clipped.
    glued = []
    for p in parts:
        if glued and (len(words(p)) < 3 or len(words(glued[-1])) < 3): glued[-1] += ' ' + p
        else: glued.append(p)
    for k, p in enumerate(glued):
        best = None
        for t in range(TAKES):
            x, sr = say(p, voice, speed * rng.uniform(.94, 1.07))
            x = trim(x, sr)
            score = min(life(x, sr), 18) - 60 * max(0, wrong(p, hear(x, sr)) - .12)
            if best is None or score > best[0]: best = (score, x)
        sure = min(sure, best[0])
        out.append(best[1])
        if k + 1 < len(glued): out.append(np.zeros(int(sr * rng.uniform(.10, .30))))
    return np.concatenate(out), sr, sure


def treat(x, sr, pitch, what):
    p = subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'f32le', '-ar', str(sr), '-ac', '1', '-i', '-', '-af',
                        f'aresample={SR},asetrate={int(SR * pitch)},aresample={SR},atempo={1 / pitch ** .7:.4f}', '-f', 'f32le', '-ac', '1', '-'],
                       input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(p.stdout, np.float32).astype(np.float64)
    y = sosfilt(butter(2, 65, 'high', fs=SR, output='sos'), y)
    n = int(.22 * SR)
    room = np.exp(-np.arange(n) / SR * 20) * rng.standard_normal(n) * .006
    room[0] = 1
    y = fftconvolve(y, room)
    if what == 'fall':
        # Down the shaft: further away, duller, with an echo.
        t = np.linspace(0, 1, len(y))
        far = sosfilt(butter(1, 1100, 'low', fs=SR, output='sos'), y)
        y = y * (1 - t) ** 1.4 + far * t * .5 * (1 - t) ** .4
        d = int(.13 * SR)
        z = np.zeros(len(y) + 4 * d)
        for k in range(4):
            z[k * d:k * d + len(y)] += y * .42 ** k
        y = z
    # Even loudness, measured on the loud parts, with only the peaks rounded off.
    e = np.sort(np.abs(y))[int(len(y) * .93):].mean()
    y = y / e * .34
    return np.where(np.abs(y) < .6, y, np.sign(y) * (.6 + .35 * np.tanh((np.abs(y) - .6) / .35)))


def main():
    models, out = Path(sys.argv[1]), Path(sys.argv[2])
    names = sys.argv[3:] or list(CAST)
    (out / 'lines.json').write_text(json.dumps(LINES, ensure_ascii=False, indent=0))
    say, hear = speaker(models), listener(models)
    for name in names:
        voice, pace, pitch = CAST[name]
        for what in LINES[name]:
            for i, (en, _) in enumerate(LINES[name][what]):
                # The performance: what is written for the eye, spelled for the ear.
                text = re.sub(r'([a-z])\1{2,}', r'\1\1', en)
                x, sr, sure = perform(say, hear, text, voice, pace * MOOD.get(what, 1))
                y = treat(x, sr, pitch, what)
                subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'libvorbis', '-q:a', '5', str(out / f'{name}_{what}{i}.ogg')],
                               input=y.astype(np.float32).tobytes(), check=True)
                print(f'{name}_{what}{i}  {len(y) / SR:.1f} s  melody {life(x, sr):.0f}  {"CHECK" if sure < 0 else ""}  {hear(x, sr).strip()}', flush=True)


if __name__ == '__main__':
    main()
