"""Turns client/scripts/lang.gd into unreal/Art/Data/lang.json, with what only the Unreal version says."""
import json
import re
from pathlib import Path

HERE = Path(__file__).parents[1]
src = (HERE / 'client/scripts/lang.gd').read_text()
s = r'"((?:[^"\\]|\\.)*)"'
text = lambda x: json.loads('"' + x + '"')
out = {k: [text(a), text(b)] for k, a, b in re.findall(r'(\w+) = \[' + s + ', ' + s + r'\]', src)}
why = src[src.index('const WHY'):src.index('## "TWO PAIR')]
out |= {text(a): [text(a), text(b)] for a, b in re.findall(s + ': ' + s, why)}
for k, v in re.findall(r'(\w+) = "([A-Z ]+)"', src[src.index('const HANDS'):]): out['h_' + k] = [v, out[k][1]]
out |= dict(
    royal=['ROYAL FLUSH', '皇家同花顺'], join_over=[' OVER ', ' 带 '], join_and=[' & ', ' 和 '], is_high=[' HIGH', ' 高'], hand_n=['HAND %d', '第 %d 手'],
    place=['PLACE', '场景'], bar=['cellar bar', '地下酒馆'], lake=['mountain lake', '雪山湖泊'], ship=['black hole', '黑洞飞船'], sub=['deep sea', '深海潜艇'],
    quality_note=['Rebuilds some shaders; the picture may stutter for a moment.', '切换后画面可能会短暂卡顿。'],
    update_found=['Updating to version %s', '正在更新到 %s 版'], update_check=['Looking for a new version...', '正在检查更新……'],
    update_placing=['Putting it in place...', '下载完成，正在安装……'], update_restart=['Done. Starting again...', '安装完成，马上重新启动……'],
    update_needed=['Version %s is needed to play.', '需要更新到 %s 版才能继续玩。'], update_retry=['TRY AGAIN', '重试'], update_hand=['DOWNLOAD BY HAND', '手动下载'],
    update_stuck=['the download stands still', '下载没有动静，请检查网络'], update_start=['the new version did not start', '新版本没有启动起来'],
    loading=['Setting the table...', '正在布置场地……'],
    update_failed=['The update did not work: %s', '更新没有成功：%s'],
    version_is=['version %s', '版本 %s'], no_core=['nohouse_core.dll is missing, so nothing can be dealt.', '缺少 nohouse_core.dll，无法发牌。'],
    rmb=['RMB', '右键'], peek=['hold to peek', '按住看牌'], peek_hint=['HOLD RIGHT MOUSE TO PEEK', '按住鼠标右键看牌'],
    tip=['tip the dealer', '给荷官小费'], tips=['TIPS', '小费'], tip_wait=['TIP AFTER YOU FOLD OR WHEN THE HAND IS OVER', '弃牌后或这手牌结束时才能给小费'],
    tip_poor=['KEEP THOSE. YOU WILL NEED THEM.', '筹码不多了，留着自己用吧'],
    leave=['LEAVE THE TABLE', '离开牌桌'], busted_sub=['The house has a strict policy about empty pockets.', '本店对口袋空空的客人有严格规定。'],
    controls=['Mouse  look around\nF  fold\nSpace  check / call\nWheel + R  raise\nHold right mouse / Q  peek at your cards\nG  tip the dealer\nHold T  talk   (or 1 to 8)', '鼠标  转动视角\nF  弃牌\n空格  过牌 / 跟注\n滚轮 + R  加注\n按住鼠标右键 / Q  看自己的牌\nG  给荷官小费\n按住 T  说话（或数字 1 到 8）'],
)
(HERE / 'unreal/Art/Data').mkdir(parents=True, exist_ok=True)
(HERE / 'unreal/Art/Data/lang.json').write_text(json.dumps(out, ensure_ascii=False, indent=0))
print(len(out), 'texts')
