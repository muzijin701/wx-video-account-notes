# OCR / ASR 评估

[English](ocr-asr-evaluation.en.md)

2026 年 6 月评估记录：技术栈选型、性能优化与样本观察结果。这些结果不保证其他媒体上的转写质量；后续记录见[验收日志](../test-cases.md#验收日志)。

## 评估技术栈

| 组件 | 引擎 | 模型 | 配置 |
| --- | --- | --- | --- |
| OCR | RapidOCR | onnxruntime CPU | 1.5 倍放大、4 汉字裁剪提前退出 |
| ASR | faster-whisper | tiny (150 MB) | 纯 CPU，自适应 `cpu_threads` 与 `num_workers` |

## OCR 优化

| 优化项 | 说明 |
| --- | --- |
| 跳过未变化帧 | 对比字幕区域像素，未变化时直接复用上一帧结果。 |
| 裁剪提前退出 | 任意候选裁剪区域识别出至少 4 个汉字即提前停止。 |
| 跳过全帧 OCR | 裁剪区域已产生有效结果时不再执行全帧 OCR。 |

## ASR

- 模型：`Systran/faster-whisper-tiny`
- 运行时：CTranslate2，采用 int8 量化
- 输出：不带标点的分段文本
- 样本结果：6 月评估中的三个视频均输出了非空文本；该指标仅衡量可用性，不代表准确率。

## 演进历史

| 日期 | 变更 |
| --- | --- |
| 2026-06-12 | 起初使用 faster-whisper tiny 配合 GPU。 |
| 2026-06-12 | 尝试 SenseVoice GPU，因 CUDA 不匹配而放弃。 |
| 2026-06-12 | 尝试 SenseVoice CPU；3 个视频中有 2 个失败。 |
| 2026-06-12 | 回到 faster-whisper CPU；3 个视频均稳定通过。 |
| 2026-06-12 | 增加 OCR 跳帧、裁剪提前退出和全帧跳过。 |
| 2026-06-12 | 增加自适应 ASR `cpu_threads` 与 `num_workers`。 |
| 2026-06-13 | 优化 OCR：无磁盘 I/O、共享解码、三候选裁剪、1.5 倍放大与 4 汉字提前退出。 |
| 2026-06-13 | 将默认 ASR 并发策略改为自适应。 |
