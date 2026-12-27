# 管理员月赛审核

[查看榜单](BOARD.md) · [打开审核工作流](https://github.com/luwenjieph-cyber/cat-cafe-cats/actions/workflows/season.yml)

1. 下月首次刷新后，从已经结票的月份找到标有 **下一件待审** 的作品。点击编号查看原帖。当前月只有暂定排名，不能提前入池。
2. 检查创意或图片与标题是否一致，是否为作者原创、允许在游戏中分发，不含私人照片、个人信息、侵权角色或不适宜内容。纯文字也可入选。图片只接受一张静态 PNG、JPG/JPEG 或纯图形 SVG，其他格式不参评。核实不了时暂缓。
3. 仓库维护者进入上方工作流，选择 **Run workflow** 和 **main**。选择 **approve**（通过）或 **reject**（拒绝），输入纯数字 Issue 编号，再运行。请逐个处理，等上一次运行结束再继续。使用 **refresh** 只更新榜单，无需填编号。
4. 等工作流显示成功，刷新榜单和 [宠物池](pool.json)。自动检查会核对锁定时的投稿内容，拒绝改稿、重复图片、超限图片和非 GitHub 附件。图片处理失败时不发布，请查看日志并决定是否拒绝该条。拒绝后下一位自动递补。
5. 最多三名，名额满后其余作品保留为候补记录。已入选作品关闭或修改后，将从今后的宠物池移除。已结满三席的月份不因后续撤稿重新开赛。

榜单以奥克兰时区为准，计划每天 00:17 刷新。GitHub 可能延迟执行定时任务。长时间无活动后如发现停用，请重新启用工作流并运行 refresh。不要直接编辑自动生成的 BOARD.md、standings.json、pool.json 或编号图片。

## 入选和上架

- **approve** 确认入选。透明 PNG 可直接生成游戏图。文字创意、非透明 PNG、JPG 和 SVG 先在榜单显示「入选待制图」，占一个名额。没有游戏图时不发占位宠物。原帖内容无需修改。
- **publish** 给已入选作品补游戏图。由维护者核对最终画稿，在原帖的**评论**里附一张透明静态 PNG（每边 64～1024 像素，最多 2 MiB），将 GitHub 附件的完整 https 地址填进 final_png，issue 填原投稿编号。也可在 approve 时直接提供这张图。只向游戏分发重新编码的 192 × 192 PNG。
- **notify** 在公告发布失败时补发，issue 填入选原帖编号。系统仅在 approve 成功后自动创建一条公开公告并提及仓库所有者。按月份和编号查重，已有公告时跳过。日常刷新、补图和拒绝不发公告。标题如「【猫咖】2027-01 月赛入选 · 小饼干」。公告仅引用入选时的名次，后续撤回以榜单为准。
- 邮件由 GitHub 向所有者的通知邮箱投递。请在 [GitHub 通知设置](https://github.com/settings/notifications) 为参与和提及启用 Email，确保没有忽略本仓库。仓库和程序都不保存邮箱地址。工作流成功表示公告已发布或已存在，不能证明邮件已收件。

## Reproducible checks

Use Python 3.11+ with Pillow and the Pacific/Auckland time zone database. Run `python -B -m unittest -v`. Fixtures use generated shapes and synthetic votes, never real submissions.
