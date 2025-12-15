#!/usr/bin/env python3
"""
CoLM单点模拟运行脚本
Community Land Model Single Point Runner

这个脚本用于管理和运行CoLM（Community Land Model）单点模拟实验。
它提供了从配置文件生成、模型编译、初始化到运行和结果合并的完整工作流程。

主要功能：
1. 从TOML配置文件生成模型所需的namelist配置文件
2. 编译模型代码
3. 初始化模型（创建输入数据）
4. 在HPC集群上运行模型（支持自动选择空闲节点）
5. 合并模型输出文件

This script is used to manage and run Community Land Model (CoLM) single-point simulation experiments.
It provides a complete workflow from configuration file generation, model compilation, initialization to running and results merging.

Main functions:
1. Generate model namelist configuration files from TOML configuration files
2. Compile model code
3. Initialize model (create input data)
4. Run model on HPC cluster (supports automatic selection of idle nodes)
5. Merge model output files

Date: 2025-02-07 19:58:43
LastEditors: Liren
LastEditTime: 2025-02-08 20:04:55
"""

# 导入 toml 库，用于处理 TOML 格式的配置文件
# Import toml library for handling TOML format configuration files
import toml

# 导入 pandas 库，用于数据处理和分析
# Import pandas library for data processing and analysis
import pandas as pd

# 导入 argparse 库，用于解析命令行参数
# Import argparse library for parsing command line arguments
import argparse

# 导入 os 库，用于与操作系统进行交互
# Import os library for interacting with the operating system
import os
import subprocess  # 用于执行系统命令 # For executing system commands
import re          # 用于正则表达式处理 # For regular expression processing

# 定义节点列表，用于模型运行时指定节点
# Define node list for specifying nodes during model runtime
# NODE_LIST = ["cu052","cu059","cu062","cu064","cu065","cu067","cu068","cu071","cu072","cu076","cu078"]
# 使用的节点数量，None表示使用所有可用的空闲节点
# Number of nodes to use, None means use all available idle nodes
USE_NODE_NUM = None


def get_idle_nodes():
    """
    获取HPC集群中可用的空闲节点
    Get available idle nodes in the HPC cluster
    
    该函数通过运行sinfo命令获取集群节点状态信息，并筛选出处于"idle"状态的esm分区节点。
    它能够处理节点列表中的范围表示（如cu[050-060]）并将其扩展为完整的节点名称列表。
    
    This function retrieves cluster node status information by running the sinfo command,
    and filters out nodes in the "idle" state from the esm partition.
    It can handle range representations in node lists (e.g., cu[050-060]) and expand them
    into a complete list of node names.
    
    返回值 Return:
        list: 空闲节点名称列表 List of idle node names
    """
    # 运行sinfo命令并捕获输出
    # Run sinfo command and capture output
    result = subprocess.run(["sinfo"], capture_output=True, text=True)

    # 检查命令是否成功执行
    # Check if command executed successfully
    if result.returncode != 0:
        print("命令执行失败:", result.stderr)
        print("Command execution failed:", result.stderr)
        return []

    # 获取输出内容
    # Get output content
    output = result.stdout

    # 初始化一个列表来保存符合条件的节点列表
    # Initialize a list to store qualified node list
    idle_nodes = []

    # 分割输出的行
    # Split output into lines
    lines = output.strip().split("\n")

    # 找到PARTITION列的位置
    # Find the position of each column in the header
    header = lines[0]
    columns = header.split()
    partition_index = columns.index("PARTITION")  # 分区列索引 Partition column index
    nodes_index = columns.index("NODES")          # 节点数列索引 Nodes column index
    state_index = columns.index("STATE")          # 状态列索引 State column index
    nodelist_index = columns.index("NODELIST")    # 节点列表列索引 Node list column index

    # 遍历行并处理符合条件的行
    for line in lines[1:]:
        parts = line.split()
        # 检查PARTITION列是esm*，但在这里我们只考虑esm
        if parts[partition_index].startswith("esm") and parts[state_index] == "idle":
            nodelist = parts[nodelist_index]

            # 处理节点列表中的范围
            # 正则表达式匹配中括号内的内容
            match = re.search(r"\[(.*?)\]", nodelist)
            if match:
                # 提取中括号内的内容
                inner_content = match.group(1)
                # 以逗号分割内容
                items = inner_content.split(",")
                expanded_nodes = []

                for item in items:
                    if "-" in item:
                        # 如果包含"-"，则表示范围
                        start, end = item.split("-")
                        # 将范围转换为整数列表
                        start_num = int(start)
                        end_num = int(end)
                        # 生成范围内的所有数字
                        numbers = list(range(start_num, end_num + 1))
                        # 将数字转换为节点名称
                        expanded_nodes.extend([f"cu{num:03}" for num in numbers])
                    else:
                        # 直接添加节点
                        expanded_nodes.append(f"cu{item:03}")

                idle_nodes.extend(expanded_nodes)

    return idle_nodes[:USE_NODE_NUM]


# 定义一个辅助函数，用于安全地从 DataFrame 中获取值
# Define a helper function to safely get values from DataFrame
def get_site_value(site_df, site_name, column):
    """
    从 DataFrame 中获取指定站点名称和列名对应的值
    Get the value corresponding to the specified site name and column name from DataFrame

    该函数根据站点名称从DataFrame中查找并返回指定列的值。
    假设每个站点名称在DataFrame中是唯一的。
    
    This function finds and returns the value of the specified column from the DataFrame
    based on the site name. It assumes that each site name is unique in the DataFrame.

    参数 Parameters:
        site_df: 包含站点信息的 DataFrame DataFrame containing site information
        site_name: 要查找的站点名称 Site name to find
        column: 要获取值的列名 Column name to get value from
    
    返回值 Return:
        查找到的值 The found value
    """
    return site_df.loc[site_df["site_name"] == site_name, column].values[0]


def get_cyclic_value(lst, index):
    """
    循环获取列表中的值，当索引超出列表长度时，从列表开头重新开始
    Get values from a list cyclically, restarting from the beginning when index exceeds list length

    该函数实现了循环索引访问列表元素的功能。当索引超出列表长度时，
    它会自动从列表开头重新计数，类似于环形缓冲区的访问方式。
    
    This function implements cyclic index access to list elements. When the index exceeds
    the list length, it automatically restarts counting from the beginning, similar to
    the access method of a circular buffer.

    参数 Parameters:
        lst: 输入的列表 Input list
        index: 要获取值的索引 Index to get value from
    
    返回值 Return:
        列表中对应索引的值 Value at the corresponding index in the list
    """
    return lst[index % len(lst)]


def read_file(file_path):
    """
    读取指定文件的所有行
    Read all lines from the specified file

    该函数以只读模式打开文件，并返回文件中所有行组成的列表。
    它使用上下文管理器(with语句)确保文件在读取后正确关闭。
    
    This function opens the file in read mode and returns a list of all lines in the file.
    It uses a context manager (with statement) to ensure the file is properly closed after reading.

    参数 Parameters:
        file_path: 文件的路径 Path to the file
    
    返回值 Return:
        文件的所有行组成的列表 List of all lines in the file
    """
    with open(file_path, "r") as f:
        return f.readlines()


def write_file(file_path, content):
    """
    将指定内容写入文件
    Write the specified content to a file

    该函数以写入模式打开文件，并将指定内容写入文件。
    如果文件已存在，它将被覆盖。使用上下文管理器确保文件正确关闭。
    
    This function opens the file in write mode and writes the specified content to the file.
    If the file already exists, it will be overwritten. A context manager is used to ensure
    the file is properly closed.

    参数 Parameters:
        file_path: 文件的路径 Path to the file
        content: 要写入的内容 Content to write to the file
    """
    with open(file_path, "w") as f:
        f.write(content)


class NameList:
    """
    处理和生成模型配置文件（namelist）的类
    Class for handling and generating model configuration files (namelist)

    该类负责从TOML配置文件中读取实验设置，并生成模型运行所需的namelist配置文件。
    它支持多实验配置，允许为不同的实验设置不同的参数，并自动处理站点信息。
    
    This class is responsible for reading experiment settings from TOML configuration files
    and generating namelist configuration files required for model running. It supports
    multi-experiment configuration, allowing different parameters to be set for different
    experiments and automatically handling site information.
    """

    def __init__(self, nml_toml, exp_name):
        """
        初始化 NameList 类
        Initialize the NameList class

        参数 Parameters:
            nml_toml: TOML 配置文件的路径 Path to the TOML configuration file
            exp_name: 实验名称 Experiment name
        """
        # 加载 TOML 文件并获取指定实验名称的配置信息
        self.nml_dict = toml.load(nml_toml)[exp_name]
        # 获取实验设置信息
        self.setting_dict = self._get_settings()
        # 基础 namelist 文件的名称
        self.base_nml = "site_base"
        # 实验列表
        self.exp_list = list(self.setting_dict.keys())

    def _get_settings(self):
        """
        获取每个实验的设置信息
        Get settings information for each experiment

        该方法从TOML配置文件中提取所有实验的设置信息，合并公共设置和实验特定设置，
        并为每个实验添加站点信息。它返回一个包含所有实验设置的字典。
        
        This method extracts settings information for all experiments from the TOML configuration file,
        merges common settings with experiment-specific settings, and adds site information for each experiment.
        It returns a dictionary containing all experiment settings.

        返回值 Return:
            包含每个实验设置信息的字典 Dictionary containing settings information for each experiment
        """
        # 公共设置信息
        common_settings = self.nml_dict["common"]
        # 实验名称列表，排除公共设置
        exp_namelist = self.nml_dict.keys() - ["common"]

        exp_settings = {}
        for exp in exp_namelist:
            # 获取当前实验的设置信息
            exp_setting = self.nml_dict[exp]
            # 设置实验名称
            exp_setting["DEF_CASE_NAME"] = exp
            # 获取站点信息
            exp_setting = self._get_site_info(exp_setting)
            # 弹出站点名称和土地数据路径
            site_name = exp_setting.pop("site_name")
            landdata_path = exp_setting.pop("landdata_path")

            exp_settings[exp] = {
                "base_settings": {
                    "site_name": site_name,
                    "landdata_path": landdata_path,
                },
                "nml_settings": {**common_settings, **exp_setting},
            }
        return exp_settings

    def _get_site_info(self, setting_dict):
        """
        从 CSV 文件中获取站点的经纬度信息，并添加到设置字典中。

        :param setting_dict: 包含站点名称的设置字典
        :return: 更新后的设置字典
        """
        # 读取包含站点信息的 CSV 文件
        site_df = pd.read_csv("/ddn_lustre/weiliren/hires_scripts/data/ED2_sites.csv")
        # 获取站点的经度信息并添加到设置字典中
        setting_dict["SITE_lon_location"] = get_site_value(
            site_df, setting_dict["site_name"], "longitude"
        )
        # 获取站点的纬度信息并添加到设置字典中
        setting_dict["SITE_lat_location"] = get_site_value(
            site_df, setting_dict["site_name"], "latitude"
        )
        return setting_dict

    def write_namelist(self):
        """
        根据设置信息生成并写入每个实验的 namelist 文件。
        Generate and write namelist files for each experiment based on settings.
        
        该方法根据存储在self.setting_dict中的实验设置信息，为每个实验生成namelist配置文件。
        它读取基础namelist文件，并根据实验设置替换或添加相应的配置项。
        
        This method generates namelist configuration files for each experiment based on the 
        experiment settings stored in self.setting_dict. It reads a base namelist file and 
        replaces or adds configuration items according to experiment settings.
        """
        # 特殊键列表，用于处理不同的赋值方式
        special_keys = [
            "DEF_simulation_time",
            "SITE_",
            "DEF_HighRes",
            "DEF_PROSPECT",
            "DEF_LAI_CHANGE_YEARLY",
            "DEF_Satellite_Params",
            "DEF_VEG_SNOW",
        ]
        # 读取基础 namelist 文件的所有行
        lines = read_file(self.base_nml)

        for exp in self.exp_list:
            # 获取当前实验的设置信息
            exp_setting = self.setting_dict[exp]["nml_settings"]
            # 获取当前实验的站点名称
            site_name = self.setting_dict[exp]["base_settings"]["site_name"]
            content = ""
            for line in lines:
                if line.startswith("!"):
                    # 保留注释行
                    content += line
                else:
                    # 获取当前行的键
                    key = line.split("=")[0].strip()
                    if key == "DEF_forcing_namelist":
                        # 特殊处理 DEF_forcing_namelist 键
                        content += f"   DEF_forcing_namelist = '/ddn_lustre/weiliren/colm_hires/common_nml/{site_name}_POINT.nml'\n"
                    elif key in exp_setting:
                        # if any(special_key in key for special_key in special_keys):
                        # 如果键值为".true."或".false."，或者是数字，则直接赋值
                        if exp_setting[key] in [".true.", ".false."] or re.match(
                            r"^-?\d+(\.\d+)?$", str(exp_setting[key])
                        ):
                            content += f"   {key} = {exp_setting[key]}\n"
                        else:
                            # 否则，作为字符串赋值
                            content += f"   {key} = '{exp_setting[key]}'\n"

                        # if exp_setting[key] in [".true.", ".false."]:
                        #     # 特殊键的赋值方式
                        #     content += f"   {key} = {exp_setting[key]}\n"
                        # else:
                        #     # 普通键的赋值方式
                        #     content += f"   {key} = '{exp_setting[key]}'\n"
                    else:
                        # 保留原行
                        content += line
            # 写入当前实验的 namelist 文件
            write_file(f"{exp}.nml", content)
            print(f"Config file {exp}.nml created successfully!")


class Site:
    """
    表示一个站点，包含模型初始化、运行和合并输出等操作的类。
    """

    def __init__(self, namelist_file, landdata_path):
        """
        初始化 Site 类。

        :param namelist_file: namelist 文件的路径
        :param landdata_path: 土地数据的路径
        """
        # namelist 文件的路径
        self.nml_path = namelist_file
        # 读取 namelist 文件并获取配置信息
        self.nml_dict = self.read_namelist(namelist_file)
        # 当前工作目录
        self.current_path = os.getcwd()
        # 土地数据的路径
        self.landdata_path = landdata_path

    def read_namelist(self, namelist_file):
        """
        读取 namelist 文件并解析为字典。

        :param namelist_file: namelist 文件的路径
        :return: 包含 namelist 配置信息的字典
        """
        nml_dict = {}
        try:
            for line in read_file(namelist_file):
                if line.startswith("!") or "=" not in line:
                    # 跳过注释行和不包含等号的行
                    continue
                # 解析键值对
                key, value = line.strip().split("=")
                nml_dict[key.strip()] = value.strip().replace("'", "")
        except FileNotFoundError:
            print(f"Error: Namelist file {namelist_file} not found.")
        return nml_dict

    def _remove_existing_landdata(self, out_path):
        """
        删除指定输出路径下的 landdata 文件或目录。

        :param out_path: 输出路径
        """
        landdata_path = f"{out_path}/landdata"
        if os.path.exists(landdata_path):
            if os.path.isdir(landdata_path):
                # 删除目录
                os.system(f"rm -rf {landdata_path}")
            else:
                # 删除文件
                os.remove(landdata_path)

    def init_model(self, batch_args=None):
        """
        初始化模型。

        :param batch_args: 批处理参数
        """
        # 获取实验名称
        exp_name = self.nml_dict["DEF_CASE_NAME"]
        # 输出路径
        out_path = os.path.join(self.nml_dict["DEF_dir_output"], exp_name)
        # 创建输出目录
        os.makedirs(out_path, exist_ok=True)
        # 切换到输出目录
        os.chdir(out_path)
        # 删除已有的 landdata 文件或目录
        self._remove_existing_landdata(out_path)
        print(f"{self.landdata_path}/landdata")
        # 创建 landdata 的符号链接
        os.symlink(f"{self.landdata_path}/landdata", "landdata")

        # 切换回原工作目录
        os.chdir(self.current_path)

        # 构建初始化模型的命令
        command = (
            f"srun {batch_args} ./mkinidata.x {self.nml_path} > logini_{exp_name}.log"
        )
        # 执行命令
        result = os.system(command)
        # 检查命令执行结果
        self._check_result(
            result, "Model initialized successfully!", "Model initialization failed!"
        )

    def run_model(self, batch_args=None, node_id=None):
        """
        运行模型。
        Run the model.

        :param batch_args: 批处理参数 / Batch processing parameters
        :param node_id: 节点 ID / Node ID
        """
        # 获取实验名称
        exp_name = self.nml_dict["DEF_CASE_NAME"]
        # 切换到原工作目录
        os.chdir(self.current_path)
        # 构建运行模型的命令
        command = f"srun {'-w ' + node_id if node_id else batch_args} ./colm.x {self.nml_path} > log_{exp_name}.log &"
        # 执行命令
        result = os.system(command)
        # 检查命令执行结果
        self._check_result(result, "Model run successfully!", "Model run failed!")

    def merge_output(self, exp_name, batch_args=None, node_id=None):
        """
        合并模型输出文件。

        :param exp_name: 实验名称
        :param batch_args: 批处理参数
        :param node_id: 节点 ID
        """
        # 输出历史数据的路径
        out_path = os.path.join(self.nml_dict["DEF_dir_output"], exp_name, "history")
        # 切换到输出历史数据的路径
        os.chdir(out_path)
        # 构建合并输出文件的命令
        command = f"srun {'-w ' + node_id if node_id else batch_args} cdo --no_history -O mergetime {exp_name}_hist_*.nc {exp_name}.nc &"
        # 执行命令
        os.system(command)
        # 切换回原工作目录
        os.chdir(self.current_path)
        print(f"Merging Complete, at {out_path}/{exp_name}.nc")

    def _check_result(self, result, success_msg, fail_msg):
        """
        检查命令执行结果并输出相应信息。

        :param result: 命令执行结果
        :param success_msg: 成功时的提示信息
        :param fail_msg: 失败时的提示信息
        """
        if result == 0:
            print(success_msg)
        else:
            print(fail_msg)
            exit(1)


def make_model():
    """
    编译模型。
    """
    # 切换到上一级目录
    os.chdir("..")
    # 执行 make 命令
    result = os.system("make")
    if result == 0:
        print("Model compiled successfully!")
    else:
        print("Model compilation failed!")
        exit(1)


def parse_args():
    """
    解析命令行参数。

    :return: 解析后的命令行参数对象
    """
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-n",
        "--namelist_file",
        type=str,
        default="namelist",
        help="Path to the namelist file",
    )
    parser.add_argument(
        "-t",
        "--toml",
        type=str,
        default="Control.toml",
        help="Path to the toml file",
    )
    parser.add_argument("-b", "--sbatch", type=str, default="", help="SBATCH 参数")
    parser.add_argument("-e", "--exp", type=str, default="EXP", help="exp name")
    parser.add_argument(
        "-c",
        "--config",
        action="store_true",
        default=False,
        help="Create the Config file",
    )
    parser.add_argument(
        "-m", "--make", action="store_true", default=False, help="Compile the model"
    )
    parser.add_argument(
        "-i", "--ini", action="store_true", default=False, help="Init the model"
    )
    parser.add_argument(
        "-r", "--run", action="store_true", default=False, help="Run the model"
    )
    parser.add_argument(
        "-f", "--merge", action="store_true", default=False, help="Merge the output"
    )
    return parser.parse_args()


def process_experiments(Nml, args, node_list=None):
    """
    处理所有实验，包括模型初始化、运行和合并输出。

    :param Nml: NameList 类的实例
    :param args: 解析后的命令行参数对象
    :param node_list: 节点列表
    """
    for exp_idx, exp in enumerate(Nml.exp_list):
        # 循环获取节点 ID
        node_id = get_cyclic_value(node_list, exp_idx) if node_list else None
        # 创建 Site 类的实例
        site = Site(
            f"{exp}.nml", Nml.setting_dict[exp]["base_settings"]["landdata_path"]
        )

        if args.ini:
            print("Initializing the model...")
            # 初始化模型
            site.init_model(args.sbatch)
        if args.run:
            print("Running the model...")
            # 运行模型
            site.run_model(args.sbatch, node_id)
        if args.merge:
            print("Merging ", exp)
            print("Merging the output...")
            # 合并输出文件
            site.merge_output(exp, args.sbatch, node_id)


if __name__ == "__main__":
    NODE_LIST = get_idle_nodes()
    print(NODE_LIST)

    # toml_file = "ED2_BGC_Control.toml"
    # 解析命令行参数
    args = parse_args()
    # 获取 TOML 文件路径
    toml_file = args.toml
    print(toml_file)
    if args.config:
        # 创建 NameList 类的实例
        Nml = NameList(toml_file, args.exp)
        print("Creating the config file...")
        # 生成并写入配置文件
        Nml.write_namelist()

    if args.make:
        print("Compiling the model...")
        # 编译模型
        make_model()

    if args.ini or args.run or args.merge:
        # 创建 NameList 类的实例
        Nml = NameList(toml_file, args.exp)
        # 根据命令行参数确定节点列表
        node_list = NODE_LIST if args.run or args.merge else None
        # 处理所有实验
        process_experiments(Nml, args, node_list)
