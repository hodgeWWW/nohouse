class_name Lang
## English and Simplified Chinese. `Lang.t("key")` anywhere.

static var zh := false
const S := {
	tagline = ["No server. No secrets. No mercy.", "没有服务器，没有暗箱，没有怜悯。"],
	practice = ["PLAY AGAINST BOTS", "人机对战"],
	lobby = ["PUBLIC LOBBY", "公开大厅"],
	lobby_sub = ["Rooms opened by anyone, anywhere. Once you join, players connect directly and can see each other's network address.", "任何人开的公开房间都在这里。进入房间后玩家之间直接连接，彼此能看到网络地址。"],
	lobby_searching = ["Looking for open rooms... This can take half a minute.", "正在寻找房间……可能需要半分钟。"],
	lobby_empty = ["No open rooms right now. Open one and wait for company.", "现在没有公开房间。开一间，等人来吧。"],
	lobby_blocked = ["The lobby cannot be reached from this network. Invite codes may still work.", "当前网络连不上大厅。邀请码仍可能可用。"],
	open_public = ["OPEN A ROOM", "开公开房间"], locked = ["password", "需要密码"], unlocked = ["open", "无需密码"],
	blinds_n = ["blinds %d/%d", "盲注 %d/%d"], other_version = ["other version", "版本不同"],
	password = ["password", "密码"], password_for = ["Password for %s", "“%s”的密码"], wrong_password = ["Wrong password.", "密码不对。"],
	who_comes = ["WHO CAN COME IN", "谁可以进来"], door0 = ["invited only", "仅限邀请码"], door1 = ["anyone", "所有人"], door2 = ["with password", "需要密码"],
	room_name = ["ROOM NAME", "房间名"], room_of = ["%s's room", "%s的房间"], need_pass = ["Set a password and the room appears in the lobby.", "设好密码后，房间才会出现在大厅里。"],
	listing_off = ["", ""], listing_working = ["Putting the room in the public lobby...", "正在把房间放进公开大厅……"], listing_on = ["The room is in the public lobby.", "房间已在公开大厅中显示。"],
	listing_blocked = ["The public lobby cannot be reached from this network. Only the invite code works.", "当前网络连不上公开大厅，暂时只能用邀请码进入。"],
	kick = ["send away", "请出"], kicked = ["The host sent you away.", "房主把你请出了房间。"],
	friends = ["PLAY WITH FRIENDS", "好友联机"],
	settings = ["SETTINGS", "设置"],
	quit = ["QUIT", "退出"],
	back = ["BACK", "返回"],
	who = ["WHO ARE YOU TONIGHT?", "今晚你是谁？"],
	opponents = ["OPPONENTS", "对手人数"],
	blinds_up = ["BLINDS GO UP EVERY", "盲注上涨间隔"],
	hands_n = ["%d hands", "%d 手"],
	never = ["never", "不涨"],
	deal_me_in = ["DEAL ME IN", "开局"],
	fold = ["FOLD", "弃牌"], check = ["CHECK", "过牌"], call = ["CALL", "跟注"],
	bet = ["BET", "下注"], raise = ["RAISE TO", "加注到"], all_in = ["ALL IN", "全下"],
	sb = ["SMALL BLIND", "小盲"], bb = ["BIG BLIND", "大盲"],
	half_pot = ["½ POT", "半池"], pot = ["POT", "底池"], min = ["MIN", "最小"], max = ["ALL IN", "全下"],
	blinds = ["BLINDS", "盲注"], hand = ["HAND", "第"], next_up = ["up in %d", "%d 手后上涨"],
	wins = ["%s WINS %d", "%s 赢得 %d"], you_win = ["YOU WIN %d", "你赢了 %d"], split = ["SPLIT POT", "平分底池"],
	you = ["YOU", "你"],
	high_card = ["high card", "高牌"], pair = ["a pair", "一对"], two_pair = ["two pair", "两对"], trips = ["three of a kind", "三条"],
	straight = ["a straight", "顺子"], flush = ["a flush", "同花"], full_house = ["a full house", "葫芦"], quads = ["four of a kind", "四条"],
	straight_flush = ["a straight flush", "同花顺"],
	busted = ["YOU FELL %s", "你坠落了 · 第 %s 名"],
	champion = ["THE TABLE IS YOURS", "这张桌子归你了"],
	champion_sub = ["Everyone else is under the floor.", "其他人都在地板下面。"],
	busted_sub = ["The bar has a strict policy about empty pockets.", "本店对口袋空空的客人有严格规定。"],
	again = ["ANOTHER ROUND", "再来一局"], leave = ["LEAVE THE BAR", "离开酒馆"], watch = ["KEEP WATCHING", "继续观战"],
	quality = ["GRAPHICS", "画质"], q0 = ["low", "低"], q1 = ["medium", "中"], q2 = ["high", "高"],
	music = ["MUSIC", "音乐"], sounds = ["SOUNDS", "音效"], language = ["LANGUAGE", "语言"], fullscreen = ["FULL SCREEN", "全屏"],
	on = ["on", "开"], off = ["off", "关"], resume = ["BACK TO THE TABLE", "回到牌桌"],
	menu = ["menu", "菜单"], space = ["Space", "空格"], wheel = ["Wheel", "滚轮"], chips = ["add chips (Shift ×5)", "加减筹码（Shift ×5）"],
	your_hand = ["YOUR HAND", "当前牌型"],
	tempo = ["ANIMATIONS", "动画速度"], tempo0 = ["relaxed", "舒缓"], tempo1 = ["normal", "正常"], tempo2 = ["quick", "快速"],
	sens = ["MOUSE SENSITIVITY", "鼠标灵敏度"],
	controls = ["Mouse: look around    F fold    Space check / call    Wheel + R raise    hold T talk", "鼠标 转动视角    F 弃牌    空格 过牌/跟注    滚轮 + R 加注    按住 T 说话"],
	croc = ["Vito", "维托"], crow = ["Quill", "羽先生"], hare = ["Clementine", "小橘"], bear = ["Bruno", "布鲁诺"], toad = ["Madame Oona", "乌娜夫人"], cat = ["Smokes", "烟灰"],
	shuffles = ["shuffles", "洗牌"], left = ["LEFT THE TABLE", "离桌"],
	called_off = ["HAND CALLED OFF", "本手作废"], called_sub = ["%s ran out. Their bets are split, yours come back.", "%s 中途离场，其下注由大家平分，你的下注退回。"],
	cheat = ["%s CHEATED", "%s 作弊"], waiting = ["Waiting for %s   %d", "等待 %s   %d"],
	talk = ["Hold to talk", "按住说话"], voices = ["VOICES", "角色语音"], fov = ["FIELD OF VIEW", "视野范围"],
	deck = ["DECK", "牌组"], full_deck = ["full deck", "标准牌"], short_deck = ["short deck", "短牌"],
	full_note = ["52 cards, ordinary hold'em.", "52 张牌，标准德州扑克。"],
	short_note = ["36 cards, no 2s to 5s. A flush beats a full house, and A-6-7-8-9 is a straight.", "36 张牌，去掉 2 到 5。同花大于葫芦，A-6-7-8-9 算顺子。"],
	bot = ["bot", "人机"], add_bot = ["add a bot", "添加人机"], bots_n = ["%d bots", "%d 人机"],
	bots_note = ["Bots run on the host's computer, so the host's machine knows the bots' cards. Yours stay secret.", "人机在房主的电脑上运行，所以房主的电脑知道人机的牌。玩家的牌仍然谁也看不到。"],
	w_bluff = ["Bluffing!", "你诈唬"], w_nice = ["Nice hand", "好牌"], w_hurry = ["Hurry up", "快点"], w_laugh = ["Laugh", "大笑"],
	w_ouch = ["Ouch", "哎哟"], w_trust = ["Trust me", "相信我"], w_cheers = ["Cheers", "干杯"],
	w_croc = ["Cigar", "吐个烟圈"], w_crow = ["Tip hat", "扶帽致意"], w_hare = ["Blow kiss", "飞吻"], w_bear = ["Slam table", "拍桌子"], w_toad = ["Fan", "扇风"], w_cat = ["Chip trick", "抛筹码"],
	your_name = ["YOUR NAME", "你的名字"], open_room = ["OPEN A ROOM", "开房间"], join_room = ["JOIN", "加入"],
	have_code = ["GOT AN INVITE CODE?", "有邀请码？"], paste = ["paste it here", "粘贴到这里"],
	friends_sub = ["You connect straight to each other. Everyone shuffles the deck, so nobody can peek or stack it.", "玩家之间直接连接。每个人都参与洗牌，没有人能偷看或做牌。"],
	room_title = ["YOUR ROOM", "你的房间"], room_guest = ["THE ROOM", "房间"],
	code_wait = ["Preparing the invite...", "正在生成邀请码……"], copy = ["COPY INVITE CODE", "复制邀请码"], copied = ["COPIED. SEND IT TO YOUR FRIENDS", "已复制，发给朋友吧"],
	code_lan = ["No internet route found: this code only works on your own network.", "未连上互联网：此邀请码只能在局域网内使用。"],
	code_ip = ["The code contains your network address, so only give it to people you trust.", "邀请码包含你的网络地址，请只发给信任的人。"],
	empty_seat = ["empty", "空位"], connecting = ["Knocking on the door...", "正在敲门……"], host_starts = ["The host starts the game.", "等待房主开始。"], need_two = ["You need at least one more player.", "至少还需要一位玩家。"],
	bad_code = ["That is not an invite code.", "这不是有效的邀请码。"],
	winner_is = ["%s TAKES THE TABLE", "%s 赢下了这张桌子"],
	unreachable = ["Nobody answered. Is the room still open?", "无人应答，房间还开着吗？"], closed = ["The room was closed.", "房间已关闭。"],
	started = ["They have already started.", "他们已经开始了。"], full = ["The room is full.", "房间已满。"], version = ["The room has a different version of the game.", "对方的游戏版本不同。"],
	no_network = ["Could not open a network connection.", "无法建立网络连接。"], no_mesh = ["Could not connect everyone to: %s", "无法让所有人连接到：%s"],
	removed = ["The others lost you and played on.", "其他人与你失去联系，已继续游戏。"], broken = ["The match had to stop.", "对局无法继续。"],
	oops = ["THE LIGHTS WENT OUT", "灯灭了"],
	croc_bio = ["Pinstripes and a gold tooth. Never blinks first.", "细条纹西装加一颗金牙，从不先眨眼。"],
	crow_bio = ["Remembers every hand you ever played.", "记得你打过的每一手牌。"],
	hare_bio = ["Sweet voice. Terrifying river bets.", "声音甜美，河牌下注吓人。"],
	bear_bio = ["Ex-boxer. Calls too much.", "退役拳手，跟注太多。"],
	toad_bio = ["Owns the pearls and possibly the building.", "珍珠是她的，这栋楼可能也是。"],
	cat_bio = ["Used to deal here. Not any more.", "以前在这里发牌，现在不了。"],
}

## Reasons that come from the core in English.
const WHY := {
	"malformed message": "消息格式错误", "key without proof": "密钥没有证明", "dishonest shuffle": "洗牌作弊",
	"false card token": "伪造牌面密钥", "missing card tokens": "缺少牌面密钥", "false accusation": "诬告他人", "illegal move": "违规操作",
	"message out of order": "消息顺序错误", "different record of the hand": "牌局记录不一致",
	"told players different things": "对不同玩家说了不同的话", "nobody is answering": "没有人回应",
}

## "TWO PAIR  K, 10" for the hand you hold.
static func hand(rank: String, of: Array) -> String:
	var n: Array = of.map(func(r): return {11: "J", 12: "Q", 13: "K", 14: "A"}.get(int(r), str(int(r))))
	if rank == "straight_flush" and int(of[0]) == 14: return "皇家同花顺" if zh else "ROYAL FLUSH"
	var top: bool = rank in ["high_card", "straight", "flush", "straight_flush"]
	if zh: return "%s  %s" % [t(rank), n[0] + (" 高" if top and rank != "high_card" else "") if n.size() == 1 else " 带 ".join(n) if rank == "full_house" else " 和 ".join(n)]
	return "%s  %s" % [HANDS[rank], n[0] + (" HIGH" if top and rank != "high_card" else "") if n.size() == 1 else (" OVER " if rank == "full_house" else " & ").join(n)]

const HANDS := {high_card = "HIGH CARD", pair = "PAIR OF", two_pair = "TWO PAIR", trips = "THREE OF", straight = "STRAIGHT", flush = "FLUSH", full_house = "FULL HOUSE", quads = "FOUR OF", straight_flush = "STRAIGHT FLUSH"}

static func t(k: String) -> String:
	if zh and WHY.has(k): return WHY[k]
	return S[k][1 if zh else 0] if S.has(k) else k

static func place(n: int) -> String:
	return str(n) if zh else str(n) + ["TH", "ST", "ND", "RD", "TH", "TH", "TH"][n]
