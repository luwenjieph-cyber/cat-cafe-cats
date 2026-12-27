# 管理员月赛审核

[查看榜单](BOARD.md) · [打开审核工作流](https://github.com/luwenjieph-cyber/cat-cafe-cats/actions/workflows/season.yml)

1. 下月首次刷新后，从已经结票的月份找到标有 **下一件待审** 的作品。点击编号查看原帖。当前月只有暂定排名，不能提前入池。
2. 检查图片与标题是否一致，是否为作者原创、允许在游戏中分发，不含私人照片、个人信息、侵权角色或不适宜内容。只接受一张有透明背景的静态 PNG。核实不了时暂缓。
3. 仓库维护者进入上方工作流，选择 **Run workflow** 和 **main**。选择 **approve**（通过）或 **reject**（拒绝），输入纯数字 Issue 编号，再运行。请逐个处理，等上一次运行结束再继续。使用 **refresh** 只更新榜单，无需填编号。
4. 等工作流显示成功，刷新榜单和 [宠物池](pool.json)。自动检查会核对锁定时的投稿内容，拒绝改稿、重复图片、超限图片和非 GitHub 附件。图片处理失败时不发布，请查看日志并决定是否拒绝该条。拒绝后下一位自动递补。
5. 最多三名，名额满后其余作品保留为候补记录。已入选作品关闭或修改后，将从今后的宠物池移除。已结满三席的月份不因后续撤稿重新开赛。

榜单以奥克兰时区为准，计划每天 00:17 刷新。GitHub 可能延迟执行定时任务。长时间无活动后如发现停用，请重新启用工作流并运行 refresh。不要直接编辑自动生成的 BOARD.md、standings.json、pool.json 或编号图片。

## Reproducible checks

Use Python 3.11+ with Pillow and the Pacific/Auckland time zone database. Run `python -B -m unittest -v`. Fixtures use generated shapes and synthetic votes, never real submissions.
