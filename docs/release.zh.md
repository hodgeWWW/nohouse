# 上传到 GitHub、发布新版本

## 第一次：把代码传上去

单个文件最大二十多 MB，文件又多，网页拖拽传不完，所以用 GitHub Desktop。
`E:\nohouse-git` 已经是连着 https://github.com/hodgeWWW/nohouse 的 Git 仓库，不用新建。

1. 从 https://desktop.github.com 下载安装 GitHub Desktop，用你的 GitHub 账号登录。
2. 菜单 **File → Add local repository**，选 `E:\nohouse-git`，点 **Add repository**。
   如果它说这个文件夹的所有者不同，点 **add an exception for this directory** 再试一次。
3. 左边会列出一千一百多个文件。左下角 **Summary** 随便写一句，比如“虚幻版”，点 **Commit to main**。
4. 点上方的 **Push origin**，等进度条走完（大约 340 MB）就传好了。

仓库要设成公开（Public），朋友的游戏才能检查到更新：仓库网页 **Settings → General**，拉到最下面 **Change visibility**。

## 以后每次更新代码

GitHub Desktop 左边会列出改动，写一句说明，**Commit to main**，再 **Push origin**。

## 发布一个新版本给朋友

1. 打开 `unreal\Config\DefaultGame.ini`，把 `ProjectVersion=` 改大一点，比如 `0.3.0` 改成 `0.3.1`。第一次发布不用改。
2. 双击 `unreal\Pack.bat`。完成后得到 `unreal\Release\NoHouse-0.3.1-windows.zip`。
3. 打开 https://github.com/hodgeWWW/nohouse/releases/new 。
4. **Choose a tag** 里输入 `v0.3.1`（v 加上同一个版本号），点 **Create new tag**。
5. 把 zip 拖到页面下方的框里，等它传完，点 **Publish release**。

zip 的名字必须以 `windows.zip` 结尾，标签必须和版本号一致，游戏靠这两样认出新版本。单个文件不能超过 2 GB。

## 朋友那边会发生什么

第一次需要把 zip 发给他们，或者让他们从 Releases 页面下载，解压后运行 `NoHouse.exe`。
之后每次启动，游戏会先去 GitHub 检查有没有新版本：

- 有新版本：停在全屏的更新界面，显示下载进度，下载完自动核对校验码、安装、重新启动。旧版本进不了主菜单。
- 没有新版本：直接进主菜单，通常只多等一两秒。
- 连不上 GitHub（断网、网络太慢）：几秒后照常进主菜单，因为这时无法知道有没有新版本。
- 查到了新版本，但下载或安装失败：显示原因，以及“重试”“手动下载”“退出”三个按钮，不会放进旧版本。

所以发布之前请自己先玩一遍打包出来的 zip：一旦发布，所有人下次启动都会被换到这个版本。
