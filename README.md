# CoLM单点模拟运行脚本
Community Land Model Single Point Runner

## 简介
该脚本用于管理和运行Community Land Model (CoLM)的单点模拟实验。它提供了从配置文件生成、模型编译、初始化到运行和结果合并的完整工作流程。

This script is used to manage and run Community Land Model (CoLM) single-point simulation experiments. It provides a complete workflow from configuration file generation, model compilation, initialization to running and results merging.

## 功能特性

### 核心功能
1. **配置文件生成**：从TOML配置文件自动生成模型所需的namelist配置文件
2. **模型编译**：编译CoLM模型代码
3. **模型初始化**：为模拟实验准备输入数据
4. **HPC节点管理**：自动检测和使用HPC集群上的空闲节点, 并根据实验需求分配节点资源（当前只支持SBATCH）
5. **模型运行**：在指定节点上运行模型模拟
6. **结果合并**：合并模型输出的多个NetCDF文件

### 高级特性
- 支持多实验并行运行
- 自动处理节点分配
- 配置文件与代码分离，便于管理
- 完整的命令行参数支持

## 依赖要求

- Python 3.x
- pandas
- toml
- CoLM模型代码
- CDO (Climate Data Operators) - 用于合并输出文件
- HPC集群环境 (带有SLURM作业管理系统)

## 安装

1. 克隆或下载脚本到本地目录：
   ```bash
   cd /path/to/your/workspace
   git clone <repository-url>
   cd CoLM_SinglePoint_Runner
   ```

2. 确保安装了所需的Python依赖：
   ```bash
   pip install pandas toml
   ```

3. 确保CoLM模型代码位于脚本的父目录中：
   ```
   /path/to/your/workspace/
   ├── CoLM/              # CoLM模型代码目录
   └── CoLM_SinglePoint_Runner/  # 本脚本所在目录
   ```

## 配置文件

脚本使用TOML格式的配置文件来定义模拟实验。配置文件包含公共设置和每个实验的特定设置。

### 配置文件示例
```toml
[common]
DEF_dir_output = "/path/to/output"
DEF_start_time = "2000-01-01"
DEF_end_time = "2000-12-31"

[EXP1]
site_name = "site1"
landdata_path = "/path/to/landdata/site1"
DEF_CASE_NAME = "EXP1"

[EXP2]
site_name = "site2"
landdata_path = "/path/to/landdata/site2"
DEF_CASE_NAME = "EXP2"
```

## 使用方法

### 命令行参数

```bash
python run_colm_singlepoint.py [OPTIONS]
```

| 参数 | 缩写 | 描述 |
|------|------|------|
| --namelist_file | -n | namelist文件路径 (默认: namelist) |
| --toml | -t | TOML配置文件路径 (默认: Control.toml) |
| --sbatch | -b | SBATCH参数 |
| --exp | -e | 实验名称 (默认: EXP) |
| --config | -c | 创建配置文件 |
| --make | -m | 编译模型 |
| --ini | -i | 初始化模型 |
| --run | -r | 运行模型 |
| --merge | -f | 合并输出文件 |

### 工作流程示例
#### 0. 准备工作
- 确保HPC集群环境已配置好，并且已加载必要的模块（如CoLM和CDO）。
- 准备好CoLM模型代码和输入数据。
- **将`run_colm_singlepoint.py`、`Control.toml`、`site_base`复制到CoLM的`run`目录中**

#### 1. 生成配置文件
```bash
python run_colm_singlepoint.py -t Control.toml -e EXP -c
```

#### 2. 编译模型
```bash
python run_colm_singlepoint.py -m
```

#### 3. 初始化模型
```bash
python run_colm_singlepoint.py -t Control.toml -e EXP -i
```

#### 4. 运行模型
```bash
python run_colm_singlepoint.py -t Control.toml -e EXP -r
```

#### 5. 合并输出文件
```bash
python run_colm_singlepoint.py -t Control.toml -e EXP -f
```

#### 6. 执行完整工作流程
```bash
python run_colm_singlepoint.py -t Control.toml -e EXP -c -m -i -r -f
```

## 注意事项

1. 确保脚本具有执行权限：
   ```bash
   chmod +x run_colm_singlepoint.py
   ```

2. 确保HPC集群环境中已安装CDO工具：
   ```bash
   module load cdo
   ```

3. 配置文件中的路径应使用绝对路径，以避免路径错误。

4. 首次运行时，建议先执行单个步骤进行测试，确保每个环节都正常工作。

5. 运行模型时，脚本会自动检测空闲节点并分配任务。可以通过修改`USE_NODE_NUM`变量来限制使用的节点数量。

## 输出文件

- **配置文件**：`{EXP_NAME}.nml` - 模型运行所需的namelist配置文件
- **日志文件**：
  - `logini_{EXP_NAME}.log` - 模型初始化日志
  - `log_{EXP_NAME}.log` - 模型运行日志
- **模型输出**：
  - `{EXP_NAME}_hist_*.nc` - 模型运行产生的历史输出文件
  - `{EXP_NAME}.nc` - 合并后的最终输出文件

## 故障排除

1. **配置文件错误**：检查TOML文件的格式和路径是否正确。

2. **编译失败**：确保CoLM模型代码位于正确的位置，并且已安装所需的编译工具。

3. **节点分配问题**：检查HPC集群的状态，确保有足够的空闲节点。

4. **输出文件问题**：确保输出目录存在并且具有写入权限。

## 联系方式

如有问题或建议，请联系脚本作者。

For questions or suggestions, please contact the script author.
