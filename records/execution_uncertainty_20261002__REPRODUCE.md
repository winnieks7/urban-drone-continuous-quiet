# 扰动实验复现

本阶段在单独目录保存设计、声学输入、原始求解、固定执行记录和重新调度结果。原论文与前一阶段实验保持原样。输入和运行代码的SHA256见`registration.json`。

## 复核和重建结果

在本目录运行以下命令，无需重新优化：

```sh
python collect.py
python source_budget_ceiling.py
/Applications/anaconda3/bin/python figures.py
python write_publication.py
python check_publication.py
```

`collect.py`检查全部冻结文件、36组完成记录、完整分区、固定基准和界。它使用运行时已保存的独立几何检查记录。`source_budget_ceiling.py`解释预先规定的最小暴露下界：求和每位客户在物理目录中的最小暴露，得到纯声源放大下的必要上限。该上限忽略联合调度限制，不是精确可行边界。

上述命令会更新派生文件。需要保存逐字节旧版本时，先复制本阶段目录。图件输出PNG预览及PDF/SVG矢量文件，数值表均来自完整汇总。

## 完整执行流程

已完成实验的输出不能覆盖。独立重复求解应建立新阶段目录，将实验代码复制后重新冻结输入。既有目录中的`prepare_inputs.py`和`run.py freeze`会拒绝覆盖已经准备或注册的文件。初次执行顺序为：

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  '/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python' sanity.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  '/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python' prepare_inputs.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  '/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python' run.py freeze
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  '/Users/diwang/Desktop/无人机论文/experiments/publication_selection/.venv/bin/python' run.py run
```

已有完成组会被复用；没有完成标记的既有目录要求先检查原因，执行器不会自行重跑覆盖。20秒限时的MILP在不同机器上可能产生不同见证或未定结果，应比较有效界和完整分类。解析排除、既有可行见证和已闭合时间界可节省调用。

执行环境复用现有Python 3.12.14、NumPy 2.5.3、SciPy 1.18.1，四个CPU工作进程、每个HiGHS一线程。绘图使用现有Anaconda Python与Matplotlib 3.7.2。未重建环境或使用远程算力。

## 固定预算与检查实现

`solver.py`以既有运营求解器为基础，仅将累计暴露约束的参照改为显式的`exposure_anchor`。实际声学系数随扰动改变，锚保持原名义位置与声源下的值。`stress_core.py`据此检查实际暴露、峰值、安静及资源。

输入准备使用向量化线段极值计算；`geometry_check.py`从原始路线节点逐段、逐接收点独立计算区间极值。固定执行即使失效也保留并重建指标。重新调度的返回和最终报告方案必须满足全部约束。检查记录中的`passed`表示重建与记录一致，`meets_all_constraints`才表示该调度满足全部模型约束。

扰动均为预设敏感性条件。位置场作用于住宅接收点代表坐标，不改变无人机路径或资源占用；重优化使用已知扰动系数。结果不估计现实失效概率或未知扰动下的鲁棒保证。36组共享18个任务/日期样本，位置场还跨日期和配对站点共享，采用描述性汇总。
