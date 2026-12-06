# ADR 0010：按 uv 来源选择 Python 解释器

[English](0010-share-python-across-skill-installations.en.md)

状态：已采纳并落地。

接受兼容的 CPython 3.13 修订版本。当启动脚本使用 PATH 上已有的 uv 时，优先复用本机已安装的兼容解释器；若本机没有可用版本，则由 uv 将 Python 安装到其用户级存储目录。

当启动脚本使用 Skill 的私有 uv 时，仅使用该 Skill 私有运行时中的兼容 Python：优先复用有效的私有解释器，否则由 uv 下载一份到该私有运行时。每个 Skill 安装副本仍保留各自独立的虚拟环境以安装锁定依赖。

这样既保持了私有回退路径的自包含性，又让已使用 uv 的用户能够在多个安装副本间共享 Python。

启动脚本如何获取 uv 本身见 [ADR 0001](0001-cross-platform-runtime.md)。
