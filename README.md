<h1 align="center">
  <img src="docs/assets/readme-banner.jpg" alt="RDK X5 × fnOS，配有 RDK X5 实物与飞牛 Logo" width="100%">
</h1>

<p align="center">
  <strong>用 RDK X5 搭建家庭 NAS</strong><br>
  文件共享 · 智能相册 · 影音服务 · BPU / VPU 硬件加速
</p>

<p align="center">
  <a href="https://github.com/xuguosheng110/rdk-x5-fnos/releases/latest"><img alt="稳定版 v0.3.4" src="https://img.shields.io/badge/stable-v0.3.4-147a63?style=flat-square"></a>
  <img alt="平台 RDK X5 ARM64" src="https://img.shields.io/badge/platform-RDK%20X5%20ARM64-263554?style=flat-square">
  <img alt="Linux 6.18.0" src="https://img.shields.io/badge/Linux-6.18.0-6d4aff?style=flat-square">
</p>

<p align="center">
  <a href="#下载与安装">下载与安装</a> ·
  <a href="#日常使用与常见问题">使用帮助</a> ·
  <a href="#加速模块">相册与影视加速</a> ·
  <a href="#todo">进展与计划</a> ·
  <a href="https://github.com/xuguosheng110/rdk-x5-fnos/issues">问题反馈</a>
</p>

## 下载与安装

**RDK X5 V1.0 家庭 NAS 快速上手**

准备一张 32 GB 或更大的 microSD 卡、读卡器和网线。准备存很多照片或视频时，可以另接 USB 数据盘。首次设置由你创建管理员，镜像不带预设登录信息。

1. **下载系统**　打开 [v0.3.4 完整镜像](https://github.com/xuguosheng110/rdk-x5-fnos/releases/tag/v0.3.4)，系统共 5 个分卷，合计约 2.55 GB，解压后的镜像约 13.16 GB。把附件 [merge-image.py](https://github.com/xuguosheng110/rdk-x5-fnos/releases/download/v0.3.4/merge-image.py) 放进空目录。在这个目录用 Python 3 执行下面的命令，下载助手会补齐分卷并校验。Windows 可将 `python3` 换成 `py -3`。

   ```sh
   python3 merge-image.py --version v0.3.4 --download
   ```

   也可以手动下载全部 `.img.xz.partNN` 到助手旁边，运行同一命令。已有完整 `.img.xz` 的用户可以直接解压。GitHub 的 Source code、内核源码和旧版 FPK 都不能写卡启动。

2. **写入系统卡**　解压得到 `rdk-x5-fnos-v0.3.4.img`，用 [RDK 写卡工具和步骤](https://developer.d-robotics.cc/rdk_x_doc/Quick_start/system-burn/burn-sd-card) 写入整张 microSD 卡。写卡会清空目标卡，包括上面的数据卷。先备份，按容量核对目标，断开无关存储设备。老用户建议换新卡保留回退路径。本版只发布完整镜像，旧版原地更新包不适用。
3. **首次登录**　卡插入 X5，接网线再上电。在路由器找到 IP，浏览器打开 `http://板卡IP:5666/`，按「开始 NAS 之旅」设置设备名、账号和密码。需要无线时，在「系统设置 → 网络设置」连接 Wi-Fi，确认无线地址能打开后再拔网线。有线和无线的地址可能不同。
4. **先选存储**　系统分区首启自动扩展到最多 16 GiB。在「系统设置 → 存储空间管理」用卡的剩余空间或空 USB 盘新建数据卷。已有飞牛卷选导入或挂载。**创建空间会清空选中的目标，已有数据的盘不要点新建。**
5. **安装想用的应用**　从欢迎页或应用中心安装「相册」「影视」，按向导选择可写数据卷。完整版已带 X5 驱动、运行库和模型，后台会在存储就绪后接入兼容版本。无需 SSH、手动降频、下载驱动或再装 FPK。只用文件共享时可跳过这两个应用。

[首次设置图解](https://help.fnnas.com/articles/v1/start/install-os) · [创建存储空间](https://help.fnnas.com/articles/v1/volume/create) · [飞牛影视帮助](https://help.fnnas.com/articles/v1/media/media_install) · [系统包与校验值](release.json)

## 加速模块

| 要做什么 | 在飞牛里怎么用 | X5 实际承担的工作 |
| --- | --- | --- |
| 相册识别人脸 | 打开「相册」完成照片目录设置，保留 AI 人脸识别开关，通过「上传 → 上传照片」导入清晰的正面人像。后台处理后查看「人物」 | 相册 0.9.14 的人脸检测、FaceID128 特征提取使用 **BPU**。本机「高级设置」默认同一人满 5 张照片才建组 |
| 按文字找照片 | 开启智能识别，等系统完成索引，再输入关键词 | 图文语义检索沿用 **CPU** 路径。结果会随关键词不同而变化，找同一人的照片建议直接进「人物」页 |
| 浏览器转码播放 | 「系统设置 → 应用 → 影视 → 访问权限 → 添加」授权视频文件夹。影视里创建媒体库，例如「其他视频」，点「媒体文件夹」旁的 +，选择刚授权的目录。播放时切换至低于源片的画质 | 影视 0.9.9 的 H.264 和 HEVC 样片实测均启用 **VPU 解码和编码**。原画可直接播放，不一定触发转码 |
| 备份与共享文件 | 在「系统设置 → 文件共享协议」开启 SMB 并设置共享目录。Windows 输入 `\\板卡IP`，macOS 在 Finder 里连接 `smb://板卡IP` | 普通文件读写走存储和网络。无需加速模块 |
| 其他应用 | 在应用中心按需安装，按应用要求选择存储卷和授权目录 | 当前适配范围是上述原生应用。第三方容器、Jellyfin、Plex、通用 FFmpeg、RAW/HEIC 缩略图、4K 并发和全部编码格式均未逐项验证 |

**怎么判断已生效？** 上传一张新照片，不要重复导入同一个文件。小样本实测后台约两分钟后出现人脸任务，时间含排队与轮询。视频可用 720p H.264 切 480p、1080p HEVC 切 720p 试播。能播放、能识别人脸只能说明功能可用。真板验收另外核对了 BPU 设备占用和 VPU 编解码通道，见[实测记录](TESTED.md)。

**「人物」为空怎么办？** 在相册右上角打开「设置 → AI 设置」，确认人脸识别和智能识别分别开启、对应模型显示安装位置。「人脸识别 → 高级设置」可查看“生成人物的最少照片数”。本机默认 5 张，请用多张不同的清晰照片，重复上传同一张图不一定建组。点击右上角「任务」可以分别看人脸识别、智能识别和缩略图进度。系统接入的 X5 人脸进程可在飞牛通用 GPU / NPU 开关关闭时使用 BPU，无需为此反复切换、重置或卸载模型。

**更新相册或影视后**，先确认数据卷在线，等几分钟让后台巡检。已知版本会按文件摘要匹配。未知版本保留原生路径，硬件加速需重新确认。需要重装时优先选「仅卸载，保留数据在原存储空间」，重装影视后重新授权视频目录。请勿向本版叠装旧独立模块或强制替换未知版本的应用文件。

## 日常使用与常见问题

- **找不到设备**　优先通过网线和路由器查地址。系统卡换新后需要重新配置网络。Windows 可试用 Type-C RNDIS 闪连，主机设 `192.168.128.1/24`，访问 `http://192.168.128.10:5666/`。本版未复测 Windows 客户端。
- **磁盘看得见，不能安装应用**　USB 盘接入只代表被识别。检查飞牛是否已挂载可写数据卷，并选为安装位置。应用程序和部分数据库仍由飞牛放在系统分区，照片、视频和模型缓存会使用所选卷，两个位置都要留出空间。
- **人物或智能搜索还没有结果**　确认人脸识别和智能识别各自的开关、照片目录授权和任务状态。大图库首次索引要更久。请勿通过清空照片或删除索引来测试。
- **影视看不到文件**　先在系统设置中给影视应用授予目标目录权限，再在影视里添加同一个目录。优先只授权需要的媒体文件夹。
- **重启后迟迟打不开**　给网络重连和应用恢复留几分钟，再查路由器地址。若反复掉线、出现卡读错或卷变只读，暂停写入，保留日志，正常关机检查卡和供电。不要格式化外置盘。详见[启动及存储排查](BOOT-ERRATA.md)。

## 当前版本与硬件加速

系统基于 fnOS ARM 1.2.0701、Linux 6.18.0。v0.3.4 为 X5 V1.0 的系统卡设置 50 MHz 上限，可能降低卡的峰值吞吐，CPU 和 Wi-Fi 时钟不随此项调整。Linux 跳过对板载 SPI NAND 的探测，系统内不能直接使用 MTD 维护该芯片。板载启动固件保持原样。

<details>
<summary>旧版本与独立模块</summary>

- [v0.3.1](https://github.com/xuguosheng110/rdk-x5-fnos/releases/tag/v0.3.1) 使用外置数据盘。[v0.3.3](https://github.com/xuguosheng110/rdk-x5-fnos/releases/tag/v0.3.3) 为历史预览，有[启动勘误](BOOT-ERRATA.md)。下载助手可用 `--version` 指定旧版。
- 独立 [FPK 0.3.5](https://github.com/xuguosheng110/rdk-x5-fnos/releases/download/v0.3.3/fnos-x5-accel-0.3.5-runtime.fpk) 供[配套旧系统](https://github.com/xuguosheng110/rdk-x5-fnos/blob/v0.3.3/README.md#加速模块)在「应用中心 → 手动安装」使用。模块编号与整机镜像分开。它不含本版的启动修复或影视 0.9.9 网页识别更新。

</details>

## 外置存储

可以把独立 USB 盘建成可写数据卷，v0.3.4 也可以在首次启动后用 TF 卡剩余空间建卷。希望把大文件留在 USB 盘时，请在创建存储空间、安装应用和选择照片目录这三步核对卷名。

- 未选好可写数据卷时，自动部署会等待。建好卷并选为应用或相册的存储位置后，系统继续准备模型。
- 空 USB 盘由用户在原生界面创建空间；创建会清空所选盘，必须按型号、容量
  和分区事实核对。
- 已有飞牛数据卷优先使用原生导入/挂载，不执行本项目自制的格式化或覆盖。
- 117 GB 测试卷的网页卸载曾提示占用。让飞牛仅停止页面列出的文件监控后，卸载
  成功。点击「去挂载」恢复原卷，并通过读写校验。其他卷和应用保持在线。
- 已知风险：部分 USB/xHCI 组合在持续读写或重枚举时会掉线；`emergency_ro`
  表示超级块只读，不能仅看 VFS 的 `rw`。出现异常先停止写入、保留现场，
  再按原生流程恢复，不要盲目重启或重建卷。

## TODO

- [x] v0.3.3 原地包与当时的完整镜像使用相同 Wi-Fi/CPU 目标清单，仍可按旧版说明回滚。
- [x] v0.3.3 基线完成空白首次设置、TF 原生创建、SMB 和两块旧数据卷导入。
- [x] 相册后装自动配置与新图 BPU；原生 H.264 / HEVC VPU 转码。
- [x] v0.3.3 回滚、复升后的两次重启，以及 CP5 s2 受控断电开机，均在一次启动内恢复服务。
- [x] V1.0 在系统卡 50 MHz 上限、Linux 跳过 SPI NAND 探测的配置下，连续热重启通过。
- [ ] 覆盖更多卡型、更多板卡及长时间满负载重启，比较系统卡吞吐。
- [ ] 继续跟踪旧预览版曾在配置无线后出现的内核 panic。本次多次重启未复现，根因尚未确认。
- [x] v0.3.3 曾公开预览镜像分卷、完整 FPK、匹配内核源码、更新包和启动勘误，21 项附件已核对服务端摘要。
- [ ] 百度网盘同步完整镜像、模块、源码和校验文件，并验证远端下载。
- [ ] 本构建的独立 Windows RNDIS 客户端复验。
- [ ] 跟踪贡献者 V0.1 板的偶发重启失联和接收缓冲分配告警。V1.0 板完成 450 MiB 无线接收，平均 11.44 MiB/s，两端 SHA-256 一致。详情见 [无线测试记录](TESTED.md)。
- [ ] 在更多 USB 控制器上验证长期读写和挂载占用。
- [ ] 新相册/影视版本发布后更新兼容清单并做跨版本回归；未知哈希保留原生路径。

## 真板验收

[本版真板结果](TESTED.md) · [启动故障与对照测试](BOOT-ERRATA.md) · [更新记录](RELEASE_NOTES.md) · [Linux 6.18 源码](KERNEL.md)

### 社区贡献

感谢 [maxma615](https://github.com/maxma615) 提交 [#2](https://github.com/xuguosheng110/rdk-x5-fnos/pull/2) 的 Type-C、单卡存储与应用兼容改进，以及 [#3](https://github.com/xuguosheng110/rdk-x5-fnos/pull/3) 的 Wi-Fi 修复和可回滚更新。本轮集成分支保留这些提交及作者信息。[#1](https://github.com/xuguosheng110/rdk-x5-fnos/pull/1) 的导航和移动端阅读思路也用于本页，封面继续使用 X5 实物与飞牛 Logo。

## 源码、协议与分发范围

本仓库公开的是 X5 适配层、镜像组装辅助、原生相册/影视适配和独立模块源码；
不包含用户照片、索引数据库、私钥、凭据、远程访问配置、开发协调日志、未采用
的模型或构建垃圾。镜像和模块中的 fnOS 用户态、Linux、D-Robotics 运行库/模型
分别适用其上游许可；本项目原创适配代码采用 [MIT License](LICENSE)，第三方
边界见 [THIRD_PARTY.md](THIRD_PARTY.md)。

维护者已确认本版本 fnOS 与 D-Robotics 组件的再分发许可。分发保留各组件原有
许可证、版权和归属；内核 GPL 对应源码随版本提供，原创适配层的 MIT 许可范围
见 [LICENSE](LICENSE)，第三方组件范围见 [THIRD_PARTY.md](THIRD_PARTY.md)。

历史版本逐文件来源见 [SOURCE-MAP.md](SOURCE-MAP.md)。v0.2.0 历史版本及
旧镜像入口保留在 Git 历史/Release 中，不与新版混用。

[飞牛帮助中心](https://help.fnnas.com/) · [飞牛论坛](https://club.fnnas.com/) ·
[RDK 社区](https://forum.d-robotics.cc/) · [RDK BSP](https://github.com/D-Robotics/x5-rdk-gen) ·
[问题反馈](https://github.com/xuguosheng110/rdk-x5-fnos/issues)

这是社区适配项目，不代表飞牛或 D-Robotics 官方背书。封面素材来自
[Switch Science 的 RDK X5 产品页](https://www.switch-science.com/products/10500)
和 [飞牛官网](https://fnnas.com/)。
