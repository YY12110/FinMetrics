# FinMetrics 0.1 · 金融计量工具型 Agent
在本课程项目中使用 Python 3.10+。保留同级“结课作业”下三张报表 ZIP 和“首批50题_内部”题库。代码依赖 numpy、pandas。不要发布 private 目录、商业数据或密钥。

## 离线复现
在本目录运行以下命令。首步将压缩包内的原表转换为最少字段的年度数据，源文件变化后需重新运行。

    python prepare.py
    python agent.py all
    python verify.py

也可以用 python agent.py Q50 单测。verify.py 默认检查最近一次完整批次所在的日志（若最近一次只运行了单题，请显式传入完整批次日志路径）。评分端单独读取参考答案，执行端不读取答案。每题新建消息上下文。日志保留计划、答案、耗时与错误。

## 模型模式
在本机环境变量中配置 FIN_ENDPOINT（兼容 Chat Completions 的完整 HTTPS 请求地址）、FIN_MODEL、FIN_KEY。先运行 python agent.py Q50 --api，再按预算决定是否运行 python agent.py all --api。后者每题最多三次调用，可能产生费用。只向接口提供工具说明、题干及重试消息。工具在本机执行固定计算，无任意生成代码执行能力。API 返回 usage 时记录用量，缺失时不估算。

## 阶段测试
首批50题的规则模式通过141项答案核验。规则根据本批题干设计，不代表模型泛化表现。固定效应采用证券代码组内去均值，QR 分解计算系数。无效工具命令可重新规划，合法但语义错误的计划仍可能得到错误答案。模拟重试测试已通过。真实 API 和两套外部对照均待测。数值核验不代替样本口径、方法及代码评分。

## DeepSeek 单题入口
双击 DeepSeek_Q50.cmd 在隐藏输入提示中粘贴本机密钥，或设置 DEEPSEEK_API_KEY。默认 deepseek-flash，关闭思考，限制每次输出128 tokens。全批命令为 python run_ds.py all。不要把密钥写入源码。费用区间按2026年12月21日官方空闲及高峰单价估算，包含有用量记录的重试，以实际账单为准。
## V0.1 批量实验
双击 DeepSeek_50.cmd。预先关闭 scores.csv，避免 Excel 锁定文件。同一时间只开一个窗口。已纳入同模型同题库的 Q50 单题实测。每题最多三次工具规划尝试，网络错误停止，重新运行会跳过已取得答案的题目和三次规划均失败的题目。未收到回执的调用可能仍产生费用，恢复时会再次请求。请勿同时启动多个进程。

private/v01 保存原始版本、baseline.jsonl、scores.csv、summary.txt。仅结果项自动计分，手工检查样本口径和代码。python batch.py --report 可离线刷新汇总。python test_resume.py 仅用临时文件和模拟响应检查恢复流程，其结果不得纳入实测。后续版本请单独保存，切勿覆盖基线或向 GitHub 上传 private。
