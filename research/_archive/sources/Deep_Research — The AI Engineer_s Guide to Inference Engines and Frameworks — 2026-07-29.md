---
title: "The AI Engineer's Guide to Inference Engines and Frameworks"
type: source
created: "2026-07-29T15:15:06.023387"
source: "https://read.theaimerge.com/p/the-ai-engineers-guide-to-inference"
word_count: 4644
tags: [research-source, web]
anchor_id: "d31df6d7c"
---
**Hey, welcome!**

Each week, I share insights on advanced, production-ready AI/ML development, _the kind of practical knowledge that rarely_ gets covered elsewhere.

_Join **[5,400+ AI/ML engineers](https://multimodalai.substack.com/subscribe)** who subscribe to level up their skills with hands-on advice, insights, and lessons I’ve learned from nearly a decade working in the AI industry._

**When** deploying machine learning models into production, inference speed becomes just as important as accuracy.

To promote an AI model (LLMs included) from research into production, the deployment lifecycle can be viewed in two distinct stages.

The research and development stage focuses on model quality, involving pre-training and post-training phases. The deployment and monitoring stage focuses on the model’s performance as part of a larger AI System.

_**This article covers everything AI Engineers need to know about Inference Engines and Serving Frameworks**, going through every available open-source solution for optimizing, compiling, and serving AI Models._

1.   The Phases of Model Development

2.   Inference Engines and Inference Frameworks

    *   ONNX and ONNX Runtime

    *   TensorRT, TensorRT-LLM

    *   vLLM, vLLM + LMCache

    *   vLLM + Ray

    *   llama.cpp

    *   Ollama

    *   NVIDIA Triton Inference Server

    *   HuggingFace TGI (Text-Generation Inference)

    *   CoreML

    *   OpenVINO, OpenVINO GenAI for Intel Hardware

3.   Distributed GenAI Inference Frameworks

    1.   NVIDIA Dynamo

    2.   vLLM + llm-D (Kubernetes)

    3.   AirBrix

    4.   Mojo and Mojo MAX Engine

4.   Conclusion

During the first stage, most AI researchers and ML Engineers could train a smaller model from scratch, something which rarely happens, and more often we use a pre-trained model, then further adapt it to downstream tasks. This bit of adapting a model to a new task is a form of **Transfer Learning**, an older term, given the rate at which the AI field progresses. (i.e [2010, A Survey on Transfer Learning](https://www.cse.ust.hk/~qyang/Docs/2009/tkde_transfer_learning.pdf)).

> Transfer learning is a technique in ML in which knowledge learned from a task is re-used in order to boost performance on a related task.

Nowadays, we hear about `fine-tuning`, `downstream task adaptation`, `post-training`, and other terms, which all refer to the core concept of Transfer Learning.

[![Image 1](https://substackcdn.com/image/fetch/$s_!TBSB!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fb21b6cc1-e708-46e6-87c1-6fa0d65a5521_3653x1250.png)](https://substackcdn.com/image/fetch/$s_!TBSB!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fb21b6cc1-e708-46e6-87c1-6fa0d65a5521_3653x1250.png)

Figure 1. In pre-training, we start with raw, unstructured data and a base model whose parameters are selected randomly. Pre-training requires more compute, more time, and is pricier.

Let’s say we want to build a model that detects objects. For that, we’d select a Computer Vision model (e.g, YOLOs, RCNN) which was pretrained on the MS COCO dataset or other detection datasets, and we’ll further `finetune` it on our custom subset of objects.

The same goes for an LLM. We’d select a pretrained model on Web text, which learned to complete the next word/token in a sentence, and further `finetune` it for summarization, chat, text entity recognition, writing poetry, or other adaptations.

> The difference being that for LLMs, the number of techniques one could use is far richer.

For LLMs, we have SFT (Structured Finetuning), RLHF (Reinforcement Learning from Human Feedback), RLAIF (R.L from AI Feedback), DPO (Direct Preference Optimization), GRPO (Group Relative Policy Optimization), and many other methods.

To group all these, the term `**post-training**` is widely used within the field, and it makes the most sense.

[![Image 2](https://substackcdn.com/image/fetch/$s_!Q6O8!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fda2f1e02-4403-438e-b491-fc88fc735476_2806x1578.png)](https://substackcdn.com/image/fetch/$s_!Q6O8!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fda2f1e02-4403-438e-b491-fc88fc735476_2806x1578.png)

Figure 2. During post-training, we prepare a high-quality subset of samples aligned with our target task, and then we further adapt the base model to our specific downstream task.

Model deployment and monitoring is the phase where most AI/ML Engineers would work in as it connects the research-engineering gap. This phase includes optimizing the model, packaging it into serving infrastructure, integrating with APIs and applications, and monitoring the end-to-end system.

> Even if a model performs well in pre-deployment tests or evals, what ultimately matters in production are its **performance metrics** with regards to the entire AI System it is in.

These performance optimizations could be grouped into 2 categories:

*   **System-wide**, which focuses more on the infrastructure part with model parallelisation across multiple GPUs or multiple Nodes, distributed processing of model feed-forward stages, caching, or speculative decoding (LLMs).

*   **Model-wide** optimizations are applied at the model level, and these include quantizations, pruning, Knowledge Distillation via Teacher/Student, or model compilation.

> You could learn more about these two categories of optimizations, on LLMs specifically by reading one of my previous articles:

With traditional Deep Learning models, such as the ones for vision-based tasks of tracking an object in a video or removing the background of an image, we would quantize or compile them on specific GPU hardware to reduce the latency and size of the model, making it run faster.

_When running AI on video, each second, there are ~30 different frames we could send to the model for inference, and since a large majority of Vision AI has to run in real-time, we need lightweight, fast models._

In the case of LLMs, inference is a bit trickier as it’s composed of 2 stages: **prefill and decode**, the former being highly parallelizable, and the latter running sequentially.

[![Image 3](https://substackcdn.com/image/fetch/$s_!ngLx!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F6c7c7b3a-f8fe-4926-92ea-95da4adae442_2918x998.png)](https://substackcdn.com/image/fetch/$s_!ngLx!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F6c7c7b3a-f8fe-4926-92ea-95da4adae442_2918x998.png)

Figure 3: In this image, we can see the Cost vs Latency for the two inference stages of LLMs, clearly showing that the decoding (sequential) stage could be a real bottleneck when increasing the model size. Image taken from the [Efficiently Scaling Transformer Inference](https://arxiv.org/pdf/2211.05102) (2022) paper.

Apart from this, LLMs are large, thus one GPU might fit the model weights, but will crash due to OOM (Out of Memory) during inference, because layer activations also have to be stored in memory.

Optimizations for large models such as LLMs include sharding the model across different GPUs (TP = Tensor Parallel, PP = Pipeline Parallel), FlashAttention (fusing attention operations into a single GPU kernel), and efficiently storing the KV-Cache for further re-uses.

Having covered the optimizations we could apply, let’s get practical and study what Inference Engines are, how they work, and which one to choose.

An **inference engine** is a specialized runtime designed to execute trained models efficiently on hardware. Between a trained model, which is usually in its default PyTorch (.pt), TensorFlow (.tf2) format, and a serving framework such as NVIDIA Triton Inference Server, FastAPI, TorchServe, BentoML, or Tensorflow Serving, there is an **inference engine**.

An inference engine optimizes a model to balance _latency, throughput, precision, and efficiency_ for it in a production scenario.

Commonly, inference engines do one or more of the following:

*   **Graph Optimization**

It analyzes the computational graph of the model and applies optimizations to reduce the graph size and depth, fusing model layers or removing redundant computations.

*   **Hardware-Specific Optimization**

Models could be compiled for target hardware accelerators such as CPU, GPU, TPU, or custom accelerators, by selecting highly tuned compute kernels for each architecture in part.

*   **Lowering Precision**

Reduces the memory footprint by quantizing layers’ precision (e.g., FP32 → FP16 → INT8/INT4).

*   **Model Pruning & Sparsity**

Pruning redundant weights or exploiting sparsity in matrices.

Since there is a major difference between traditional deep learning models and generative models, an inference engine will apply different optimizations.

These include the traditional compilers such as ONNX Runtime, TensorRT (NVIDIA), OpenVino (Intel), and CoreML (Apple).

> From the above-mentioned list, only ONNX Runtime is cross-compatible with multiple accelerators.

Let’s see why.

ONNX stands for (open-neural-network-exchange) and is an open-source standard for representing deep learning models. An ONNX model is a serialized file containing the computation graph, architecture, weights, and other parameters.

When we convert a model to ONNX, the graph of operations is represented in an internal format (ONNX IR), which can be interpreted by other Inference Engines that will further transform this IR into their internal representation.

> An important to be made is that ONNX is a model format, we could use to serialize a model into, whereas [ONNX Runtime](https://onnxruntime.ai/docs/) is an Inference Engine that can run ONNX models.

When we run inference via ONNX Runtime, an inference session object is created, which loads the model graph, decodes the operator, and partitions the graph of operations based on the Execution Provider.

Execution providers in ONNXRuntime are the target platforms the model should be optimized for (CPU, CUDA, ROCm).

[![Image 4](https://substackcdn.com/image/fetch/$s_!CIKZ!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fd835f553-6872-4f03-bb9c-a74895af435d_3600x3600.png)](https://substackcdn.com/image/fetch/$s_!CIKZ!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fd835f553-6872-4f03-bb9c-a74895af435d_3600x3600.png)

Figure 4: Illustrating what the inference workflow looks like when using the ONNXRuntime inference engine.

After you’ve converted a model to the ONNX format, you can view its graph architecture using **[Netron](https://netron.app/)**, which is a JavaScript application that parses model files. Research engineers often use Netron to analyze models.

[![Image 5](https://substackcdn.com/image/fetch/$s_!hSyl!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F5468671f-551f-46c1-a7e5-3ad67d017955_1934x1444.png)](https://substackcdn.com/image/fetch/$s_!hSyl!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F5468671f-551f-46c1-a7e5-3ad67d017955_1934x1444.png)

Figure 5. Visualizing an ONNX model using Netron Web Viewer. Taken from the netron.app viewer.

From ONNX, a model could be further converted into other Inference engine formats, such as OpenVino for Intel CPUs and GPUs, Core ML for Apple devices, or TensorRT for NVIDIA GPUs.

The TensorRT compiler is specifically designed to maximize performance on NVIDIA GPUs, due to its low-level integration with the underlying CUDA kernels, cuDNN routines, and NVIDIA GPUs.

[![Image 6](https://substackcdn.com/image/fetch/$s_!1oH-!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F81ab0846-9a02-433f-9c7d-1bc23dbcd904_1940x1946.gif)](https://substackcdn.com/image/fetch/$s_!1oH-!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F81ab0846-9a02-433f-9c7d-1bc23dbcd904_1940x1946.gif)

Figure 6: How a model graph is decoded and optimized with TensorRT.

Before compiling a model to TensorRT, one would have to convert it to the standardised ONNX format first. Further, TensorRT applies a series of optimizations that are closely related to the NVIDIA GPU architecture this model is built for.

> When using TensorRT, if we compile a model for the A100 GPU, we’ll have to repeat the entire process for other GPUs.

TensorRT is tightly related to how many CUDA and Tensor Cores, how many SM (Streaming Multiprocessors) a GPU has, what’s the overall Compute Capability (CC) of the GPU, and more.

> You could learn more about GPUs, GPU Programming and CUDA by reading my previous article on **[GPU Programming](https://multimodalai.substack.com/p/the-mlai-engineers-starter-guide)**.

Here are two key optimizations that TensorRT brings that have a large impact on performance:

*   **Kernel Fusion** - distinct kernels can be fused and calculated on a single data flow. For example, we can fuse a convolution kernel followed by ReLU, and compute the results on a single pass through the data.

*   **Kernel Auto-Tuning** - CUDA programming is based on Threads and Blocks, and kernel auto-tuning detects the optimal n_of_threads and n_of_blocks for the specific GPU Architecture, based on its CUDA Cores and Tensor Cores counts.

Because TensorRT is general-purpose, let’s walk through how an LLM model is converted into a TensorRT engine.

TensorRT-LLM is a high-level Python API to build TensorRT engines that contain transformer-specific optimizations. It provides state-of-the-art optimizations, including custom attention kernels, in-flight batching, paged KV caching, transformer quantizations (FP8, INT4, SmoothQuant), speculative decoding, and much more, to perform inference efficiently on NVIDIA GPUs.

[![Image 7](https://substackcdn.com/image/fetch/$s_!h9gt!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fa7d56f2d-bdad-491e-bf22-b5d77986dcc7_3000x2015.png)](https://substackcdn.com/image/fetch/$s_!h9gt!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fa7d56f2d-bdad-491e-bf22-b5d77986dcc7_3000x2015.png)

Figure 7: Comparison between TensorRT and TensorRT-LLM across the purpose, optimizations used, and learning curve.

To optimize an LLM using TensorRT-LLM, the team at NVIDIA published the code workflow for each LLM variant. For example, Llama models follow a different optimization configuration than Gemma or Mistral models.

To find the model compatibility and steps to optimize and serve TensorRT-LLM engines, see the library [models section on GitHub.](https://github.com/NVIDIA/TensorRT-LLM/tree/main/tensorrt_llm/models)

> With TensorRT-LLM, after optimizing a model, we don’t get a monolithic engine file, but multiple sub-engines connected as a pipeline.

Each sub-engine is responsible for a part of the model in the inference workflow:

*   **Tokenizer Engine** - this is the optimized model that does token-preprocessing before passing the sequence to the LLM.

*   **The Transformer Model** - this is the TensorRT engine of the transformer model.

*   **Detokenizer Engine** - this block decodes token IDs back to text tokens, also integrating in-flight-batching and optimized kernels.

*   **The BLS Model Pipeline** - this is the pipeline composer, a Business Logic Scripting module chaining the blocks.

TensorRT-LLM is designed for large-scale deployments, squeezing the best out of the GPUs. Simpler engines that have comparable results on latency for small-mid scale deployments are vLLM and SGLang.

vLLM is a high-throughput and memory-efficient inference engine for serving Large Language Models. It was originally developed in the [Sky Computing Lab at UC Berkeley](https://sky.cs.berkeley.edu/), and it quickly evolved into a community-driven project. Being built mostly in Python (80+%) with a bit of CUDA and C++ (~13%) for Attention kernels and other optimizations, vLLM became popular amongst AI Engineers who need to deploy LLMs at scale.

[![Image 8: Single sequence generation with Llama models on the ShareGPT dataset with various NVIDIA hardware](https://substackcdn.com/image/fetch/$s_!BIl2!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F8ae1d900-bffd-4477-abac-ae99755f4c50_1170x358.png)](https://substackcdn.com/image/fetch/$s_!BIl2!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F8ae1d900-bffd-4477-abac-ae99755f4c50_1170x358.png)

Figure 8: How inference throughput compares between vLLM, HF Transformers, and HF TGI (Text Generation Inference) engines to run LLMs. Taken from vLLM GitHub page.

Amongst the optimizations vLLM brings to the table, two key techniques that improve performance are Paged Attention and Continuous Batching.

Paged Attention is a mechanism for efficient management of attention key and value memory, which could improve LLM serving ~24x using 50% less GPU memory compared with traditional methods.

In LLM inference, having a starting prompt, the prefill phase computes the initial attention states Keys (K) and Values (V). Next, with each decoding step, we get a new token into the sequence (i.e, completion tokens) and the K, V states have to be updated.

To avoid computing these states on each iteration, vLLM uses Paged Attention to store previous states, and re-computing only the current token state.

Static batching waits for all sequences in a batch to finish. For LLMs, since inference requests will have different lengths, continuous batching dynamically replaces completed sequences with new ones at each iteration.

This allows new requests to fill GPU slots immediately, resulting in higher throughput, reduced latency, and more efficient GPU utilization.

> You could dive into more detail about vLLM, and learn how to get started with vLLM by reading my previous article.

One important add-on to vLLM is LMCache, which adds a different layer on how vLLM processes and reuses the KV Cache in its built-in Paged Attention mechanism.

**[LMCache](https://github.com/LMCache/LMCache)** aims to reduce TTFT (Time To First Token) and increase throughput, especially under long-context scenarios. Compared to other serving frameworks, it caches reusable texts across various locations, including (GPU, CPU DRAM, Local Disk), caching entire reused text KV Cache, not only prefixes.

[![Image 9: performance](https://substackcdn.com/image/fetch/$s_!N-lL!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F97405c79-ccbd-457d-b09c-f1f936c492b9_3630x1480.png)](https://substackcdn.com/image/fetch/$s_!N-lL!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F97405c79-ccbd-457d-b09c-f1f936c492b9_3630x1480.png)

Figure 8.1. LMCache will cache and reuse longer token KV Cache, not only prefixes. This reduces the GPU cycles, speeding up the prefill phase. Taken from the GitHub Page.

This next set of Inference Engines is more specialized, either architecture-bound bound such as CoreML for Apple Devices, or use-case bound, such as llama.cpp for LLMs.

CoreML is Apple’s framework for on-device inference. Models in this format leverage the unified CPU & GPU memory and the Neural Engine components in Apple chips.

[![Image 10: 1314](https://substackcdn.com/image/fetch/$s_!-8lV!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fd886eb47-01a2-409c-bf59-76a074438160_1314x875.png)](https://substackcdn.com/image/fetch/$s_!-8lV!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fd886eb47-01a2-409c-bf59-76a074438160_1314x875.png)

Figure 9. The savefile format of a CoreML Model Package, to be deployed on Apple Devices (iPhone, iPad, MacBook). Taken from CoreML Docs.

On Apple devices, all memory is unified. You no longer need a separate GPU with dedicated VRAM because the entire model is loaded into the shared memory pool (RAM + GPU + CPU).

> See **[this tutorial](https://machinelearning.apple.com/research/core-ml-on-device-llama)** on how to port Llama-3.1 with CoreML.

The CPU, GPU, and Neural Engine can access model parameters directly from this unified memory, without transferring data back and forth, which allows developers to load larger models.

> See **[this benchmark](https://dev.to/ocodista/deepseek-r1-7bs-performance-on-a-developers-macbook-3mg2)** on running DeepSeek R1 on a MacBook Pro M2.

OpenVINO is an open-source toolkit developed by **Intel** for optimizing and deploying deep learning models. It enables AI inference on a variety of Intel hardware, including CPUs, GPUs, and VPUs, with a "write-once, deploy-anywhere" approach.

Initially, OpenVINO was popular for computer vision models, since most AI deployments that needed to run efficiently on smaller devices or at the edge were based on vision tasks. As a result, OpenVINO was heavily optimized for CV and CNN-based models.

Today, OpenVINO also provides a GenAI blueprint to optimize and serve LLMs using the OpenVINO runtime. To do that, you could either use the `_optimum-cli_` from HuggingFace to convert your LLM to OpenVino format, or download a pre-compiled OpenVino profile.

[![Image 11](https://substackcdn.com/image/fetch/$s_!nZoA!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ff80d5fd2-22dc-4635-9ca9-a70e2dda6f72.svg)](https://substackcdn.com/image/fetch/$s_!nZoA!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ff80d5fd2-22dc-4635-9ca9-a70e2dda6f72.svg)

Figure 10. Serving an LLM from HuggingFace using the OpenVino GenAI library. This presents 2 methods to compile an OpenVino profile: using the HF optimum-cli optimizer tool or downloading a pre-compiled profile. Taken from the GitHub Page.

> Find more about **[OpenVINO](https://github.com/openvinotoolkit/openvino)** and **[OpenVINO GenAI](https://github.com/openvinotoolkit/openvino.genai)** in the official docs.

**llama.cpp** is a high-performance C/C++ inference engine to run LLMs locally with minimal dependencies. Being built in a low-level language, and with every system being able to run C and C++, it’s compatible with a wide range of target architectures, making it portable.

[![Image 12: Llama.cpp - Wikipedia](https://substackcdn.com/image/fetch/$s_!IKqK!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F96d40b3f-6d02-4cdf-93f2-6aa2ed7d2de0_389x129.png)](https://substackcdn.com/image/fetch/$s_!IKqK!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F96d40b3f-6d02-4cdf-93f2-6aa2ed7d2de0_389x129.png)

Figure 11.1 The LLaMA C++ Logo. Taken from Google Images.

Based on your system architecture, llama.cpp binaries are built with the appropriate backends, such as:

*   **BLAS**(Basic Linear Algebra Subprograms) for all architectures

*   **CUDA** for NVIDIA GPUs.

*   **HIP**for AMD GPUs.

*   **MPS** (Metal Performance Shaders) for Apple M-series.

> In this context, a backend is nothing more than an execution engine that translates model operations into hardware-specific instructions.
> 
> 
> See the full list of supported llama.cpp **[Backends](https://github.com/ggml-org/llama.cpp?tab=readme-ov-file#supported-backends)**.

One key component of the llama.cpp ecosystem is the GGUF binary model format. On HuggingFace, the recommended model storage format is **[safetensors](https://huggingface.co/docs/safetensors/en/index)**, which stores tensor-only data. GGUF is llama.cpp compatible, and it stores tensors and rich metadata.

[![Image 13](https://substackcdn.com/image/fetch/$s_!i9_A!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F2d7e150e-5fb0-4bbc-b1e1-1ccb71a8ef9a_3072x2236.png)](https://substackcdn.com/image/fetch/$s_!i9_A!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F2d7e150e-5fb0-4bbc-b1e1-1ccb71a8ef9a_3072x2236.png)

Figure 11.2 The GGUF compressed format to store LLM weights, parameters, and rich metadata. Taken from HuggingFace.

GGUF standardizes how weights, tokenizers, and metadata are stored, making models portable across different backends (CPU, CUDA, Metal, Vulkan, etc.), enabling faster model loading times.

> See this **[extensive tutorial](https://blog.steelph0enix.dev/posts/llama-cpp-guide/)**, on getting started with llama.cpp.

Having covered a majority of Inference Engines, the next component of an AI Inference stack is the Serving Framework. Besides parsing the inference engine and executing it, a Serving Framework takes care of managing the inference server.

This includes system-wide optimizations, batching, request-response mapping, and more.

In this section, we’ll describe 4 Serving Frameworks while using the LLM serving use-case. We won’t cover TorchServe or TensorFlow Serving, as these are more general-oriented.

TGI is a toolkit for deploying and serving LLMs, enabling high-performance text generation for the most popular open-source LLMs.

As with any other Serving Framework, TGI is built on two components: a Web Server in Rust to handle batching and request routing, and the LLM Executor from the HuggingFace Transformers library to run the token sequence through the LLM.

Notable system-wide optimizations that TGI offers are:

*   Tensor Parallel - to distribute larger models as shards on multiple GPUs.

*   FlashAttention plugin that fuses the Attention operations as a single kernel, to reduce the memory footprint and increase token throughput.

*   Continuous Batching and Paged Attention

[![Image 14: Text Generation Inference](https://substackcdn.com/image/fetch/$s_!u7wk!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F56f0b49e-9b19-46a2-a252-a15e7ce771fd_7178x4390.png)](https://substackcdn.com/image/fetch/$s_!u7wk!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F56f0b49e-9b19-46a2-a252-a15e7ce771fd_7178x4390.png)

Figure 12. HuggingFace TGI architecture, composed of the Rust web server and the high-level Python API from the HuggingFace Transformers library to execute the LLM feedforward. Taken from TGI HuggingFace Page.

> Find more about **[TGI](https://huggingface.co/docs/text-generation-inference/en/index)** and how to get started.

Ollama can be considered as a wrapper over llama.cpp, to serve LLMs locally.

Similarly to TGI on the architecture side, Ollama runs GGUF models through llama.cpp as the Inference Engine, but builds an optimized Web Server in GO to handle batching, system-wide optimizations, or request-response routing.

> Getting up-and-running with llama.cpp is no easy-feat, and Ollama aims to simplify that by providing an easy-to-use workflow to run LLMs.

[![Image 15](https://substackcdn.com/image/fetch/$s_!ZQM7!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F653b97d5-57c5-4efc-8085-bad885718fb5_1044x1374.png)](https://substackcdn.com/image/fetch/$s_!ZQM7!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F653b97d5-57c5-4efc-8085-bad885718fb5_1044x1374.png)

Figure 13. Downloading the Ollama installer. Taken from the ollama landing page.

With Ollama, you can download the installer and launch it, which will automatically start an Ollama Server and keep it alive. Further, using the Ollama UI or the CLI, you could pull models and serve them.

> In reality, Ollama models are GGUF profiles stored under the Ollama’s own model format called Modelfile. These GGUFs are executed by llama.cpp underneath.
> 
> 
> Ollama provides the ecosystem around it.

Ollama Server exposes OpenAI-compatible API endpoints you could integrate further into your applications.

> Find more about **[Ollama](https://github.com/ollama/ollama/tree/main/docs)**, how it works and how to get started.

NVIDIA’s Triton Inference Server is one of the most mature and production-ready serving frameworks out there. Even if its learning curve is high and is quite complex to master, Triton Server is strictly optimized for AI workloads in production.

[![Image 16](https://substackcdn.com/image/fetch/$s_!y4j6!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F8d0a449d-9b23-44af-8ad2-4a020fc07c87_2300x2304.gif)](https://substackcdn.com/image/fetch/$s_!y4j6!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F8d0a449d-9b23-44af-8ad2-4a020fc07c87_2300x2304.gif)

Figure 14. How NVIDIA’s Triton Inference Server works underneath. Models are loaded from the model repository and deployed. Triton Server comes with built-in telemetry via Prometheus, exposing key metrics on both hardware and model performance.

NVIDIA Triton Server supports multiple Inference Engines, such as TorchScript, TensorFlow, ONNX, TensorRT, and, more recently, it can also serve TensorRT-LLM engines.

> Learn more about NVIDIA Triton Server in this hands-on article.

Dynamo is the newest serving framework from NVIDIA that focuses strictly on LLM inference. Referred to as `Triton Server successor`, Dynamo focuses on distributed inference of large LLMs and particularly Reasoning LLMs.

One of the key optimizations of Dynamo is **[Disaggregated Serving](https://arxiv.org/abs/2401.09670)**.

> If you remember, LLM inference has two stages, prefill and decode, with the decode part predicting one token at a time - Dynamo focuses on parallelizing the decode stage on multiple GPUs or Nodes.

Dynamo supports and can serve both TensorRT-LLM and vLLM engines, with the former getting the SOTA results on NVIDIA GPUs.

[![Image 17](https://substackcdn.com/image/fetch/$s_!r0gr!,w_2400,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F17e9eeaa-9673-48c6-bb02-b68a94b1ba56_5843x3130.png)](https://substackcdn.com/image/fetch/$s_!r0gr!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F17e9eeaa-9673-48c6-bb02-b68a94b1ba56_5843x3130.png)

Figure 15. How NVIDIA Dynamo works underneath. This diagram is an edited version of the original, where I overlaid key details on how each component works.

One key component of Dynamo is the NIXL (NVIDIA Inference Xfer Library), which enables high-performance point-to-point communication, allowing for the KV-Cache computed on a set of distributed nodes to be accessed and shared fast, reducing the time it takes for prefill & decode inference steps.

> Check this previous article with a full, in-depth walkthrough of NVIDIA Dynamo.

Similar to Dynamo, AirBrix is an **[open-source](https://github.com/vllm-project/aibrix)** initiative designed to provide essential building blocks to construct scalable GenAI inference infrastructure, **built by the same team behind vLLM.**

Airbrix distributes the inference infrastructure on top of a Kubernetes cluster, with the Control Plane handling the Model Metadata stores, which could include LoRA Adapters or fully-finetuned model checkpoints, Load Balancing, the Autoscaler of Inference Endpoints, and Controllers.

The actual inference workload is distributed across a set of Kubernetes Pods, with each Pod serving a vLLM Engine with a built-in Model Loader, WatchDog for metrics, and autoscaling triggers. To share the KV-Cache across multiple vLLM Instances, AirBrix uses KV-Cache-specific pods, mounted as side-cars to the runtimes serving the models.

> For cross-pod KV-Cache, AirBrix could also use the **NVIDIA NIXL** Library.

[![Image 18: aibrix-architecture-v1](https://substackcdn.com/image/fetch/$s_!D6Pt!,w_2400,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F87547456-47b0-4469-b0a4-ad210fca6d50_1258x1026.jpeg)](https://substackcdn.com/image/fetch/$s_!D6Pt!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F87547456-47b0-4469-b0a4-ad210fca6d50_1258x1026.jpeg)

Figure 16. Airbrix architecture. Taken from the GitHub Page.

**[llm-d](https://github.com/llm-d/llm-d)** follows the same principles of AirBrix and Dynamo. It uses vLLM as model server and engine, Inference Gateway as request scheduler and balancer, and Kubernetes as infrastructure orchestrator and workload control plane.

To share KV-Cache across Pods and Nodes, it can also use NVIDIA NIXL or DCN libraries, and for pod-persistent independent KV-Cache, it can use LMCache or Host Memory.

[![Image 19: llm-d Arch](https://substackcdn.com/image/fetch/$s_!EO3o!,w_2400,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffb7a3463-1df9-463e-837c-57f3573aadd7_859x474.svg)](https://substackcdn.com/image/fetch/$s_!EO3o!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffb7a3463-1df9-463e-837c-57f3573aadd7_859x474.svg)

Figure 17. The LLM-d architecture showcases how it distributes LLM Inference workloads on top of a Kubernetes Cluster. It uses vLLM as the Engine and Serving mechanism, and routes requests via the Inference Gateway to the appropriate Pods in the Inference Pool. Taken from the GitHub Page.

Developed by Modular, Mojo aims to combine the flexibility and usability of Python with the raw performance of languages such as C++ or Rust.

Mojo is designed to become a superset of Python, focusing on familiar syntax while adding systems-level features for performance and control.

An AI Engineer wants the performance without having to write custom kernels for every accelerator, such as CUDA for NVIDIA GPUs or ROCm for AMD. Mojo’s ambition is to make this possible.

To understand how, let’s go through a few details at the compiler level.

Python is an interpreted language. The source code you write is compiled into bytecode, which the CPython interpreter executes through its virtual machine.

Mojo, like C++ or Rust, is a compiled language, but it works differently. In C++, for instance, if you build a library for x86 CPUs, you need to rebuild it again for ARM64 (e.g, Apple M-series chips).

Mojo avoids this limitation by building on LLVM. Instead of targeting one architecture directly, it translates source code into **[MLIR](https://mlir.llvm.org/)** (Multi-Level Intermediate Representation). MLIR contains a set of different dialects with primitives for multiple hardware targets (NVIDIA, AMD, TPU, CPU, etc.).

[![Image 20](https://substackcdn.com/image/fetch/$s_!8Xl9!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffd79f54a-e9a3-4e5a-9a80-7593a27e9a47_893x718.png)](https://substackcdn.com/image/fetch/$s_!8Xl9!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffd79f54a-e9a3-4e5a-9a80-7593a27e9a47_893x718.png)

Figure 17. The Model to Hardware workflow using Mojo. Taken from the Modular Blog.

**MAX Engine**is Modular’s next-generation compiler and runtime library for running AI inference and serving AI Models.

Similar to other serving frameworks, MAX Engine can take a trained model either in PyTorch (TorchScript), ONNX, or native Mojo formats, and serve it on a wide range of hardware, based on the principles discussed above.

[![Image 21: MAX: AI Compute Platform](https://substackcdn.com/image/fetch/$s_!Lr_h!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F30604fd3-ee89-4561-95ab-1fe218a72338_634x567.svg)](https://substackcdn.com/image/fetch/$s_!Lr_h!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F30604fd3-ee89-4561-95ab-1fe218a72338_634x567.svg)

Figure 18. Architecture of the Mojo MAX Engine. Taken from the MojoMAX landing page.

**[LMDeploy](https://github.com/InternLM/lmdeploy)**is a toolkit for compressing, deploying, and serving LLM.

[![Image 22: v0 1 0-benchmark](https://substackcdn.com/image/fetch/$s_!JK-l!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F0cdc9d38-be9e-45ae-9cbc-11a36d1c401f_4786x1453.png)](https://substackcdn.com/image/fetch/$s_!JK-l!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F0cdc9d38-be9e-45ae-9cbc-11a36d1c401f_4786x1453.png)

Figure 17. LM Deploy engine compared to vLLM, achieving higher request throughput and more efficient output tokens saturation when increasing the batch size. Taken from the GitHub Page.

In this article, we started by explaining the phases of Model Development and Deployment, a workflow that every AI model likely follows. We covered pre-training, post-training, and what to consider before deploying an AI model as part of a larger System.

On that topic, we covered a wide range of AI inference engines and serving frameworks, each designed for different deployment scenarios.

Each has its strengths, and in only a few cases will one be better than another. The core optimizations are the same overall, with minor changes in between.

As a rule of thumb:

→ Use _**OpenVINO**_ when your deployment targets are Intel CPUs and GPUs. 

→ For Apple devices, focus on _**CoreML**_ and _**llama.cpp.**_

→ To test things out and run LLMs locally, go with **Ollama**.

→ To debug models and store them in a standardized, multi-compatible format, you might want to choose _**ONNX**_.

→ Experimental yet promising is the **Mojo MAX Engine**, which is cross-compatible with any type of hardware.

→ For a large majority of LLM deployments, _**vLLM**_ is enough.

→ If you want more control, with more complexity, choose _**llama.cpp**_

→ For real large-scale deployments, stick to **TensorRT** and **TensorRT-LLM** Inference Engines and choose NVIDIA **Triton**, NVIDIA **Dynamo**, vLLM + llm-D or AirBrix for large-scale distributed inference.

The key takeaway: there is no one-size-fits-all runtime.

The right choice depends on your **hardware**, your **latency** vs. **throughput** needs, and whether your model is running in the cloud or on the edge.

-

> Thank you for reading, hope you learned a lot!
> 
> See you next week!

_What Is Transfer Learning? A Guide for Deep Learning | Built In_. (2022). Built In. [https://builtin.com/data-science/transfer-learning](https://builtin.com/data-science/transfer-learning)

Lambert, N. (2025, January 8). _The state of post-training in 2025_. Interconnects.ai; Interconnects. [https://www.interconnects.ai/p/the-state-of-post-training-2025](https://www.interconnects.ai/p/the-state-of-post-training-2025)

‌_ONNX Runtime | Home_. (2025). Onnxruntime.ai. [https://onnxruntime.ai/](https://onnxruntime.ai/)

‌Shah, A. (2024, February 21). _NVIDIA TensorRT-LLM Revs Up Inference for Google Gemma_. NVIDIA Technical Blog. [https://developer.nvidia.com/blog/nvidia-tensorrt-llm-revs-up-inference-for-google-gemma/](https://developer.nvidia.com/blog/nvidia-tensorrt-llm-revs-up-inference-for-google-gemma/)

‌Razvant, A. (2024, August 6). _3 Inference Engines for optimal model throughput_. Substack.com; Neural Bits. [https://multimodalai.substack.com/p/3-inference-engines-for-optimal-throughput](https://multimodalai.substack.com/p/3-inference-engines-for-optimal-throughput)

‌Razvant, A. (2025, March 27). _How does vLLM serve LLMs efficiently at scale?_ Substack.com; Neural Bits. [https://multimodalai.substack.com/p/unpacking-vllm-distributed-inference](https://multimodalai.substack.com/p/unpacking-vllm-distributed-inference)

‌_Core ML | Apple Developer Documentation_. (2025). Apple Developer Documentation. [https://developer.apple.com/documentation/coreml](https://developer.apple.com/documentation/coreml)

‌_openvinotoolkit/openvino: OpenVINO TM is an open source toolkit for optimizing and deploying AI inference_. (2025, June 18). GitHub. [https://github.com/openvinotoolkit/openvino](https://github.com/openvinotoolkit/openvino)

‌_GGUF_. (2025). Huggingface.co.[https://huggingface.co/docs/hub/en/gguf](https://huggingface.co/docs/hub/en/gguf)

‌_ggml-org/llama.cpp: LLM inference in C/C++_. (2025). GitHub. [https://github.com/ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp)

‌_Text Generation Inference_. (2025). Huggingface.co. [https://huggingface.co/docs/text-generation-inference/en/index](https://huggingface.co/docs/text-generation-inference/en/index)

‌_Ollama_. (2025). Ollama. [https://ollama.com/](https://ollama.com/)

‌_Reminder: You don’t need ollama, running llamacpp is as easy as ollama. Ollama i... | Hacker News_. (2024). Ycombinator.com. [https://news.ycombinator.com/item](https://news.ycombinator.com/item?id=40693391#:~:text=Ollama%20is%20just%20a%20wrapper%20over%20llamacpp.&text=Llamacpp%20is%20great%20but%20saying,Ollama%20just%20isn't%20true.&text=It%20actually%20is%20true.,OpenAI%20compatible%20server%20using%20llama.)

_ai-dynamo/dynamo: A Datacenter Scale Distributed Inference Serving Framework_. (2025, August 12). GitHub. [https://github.com/ai-dynamo/dynamo](https://github.com/ai-dynamo/dynamo)

Team, Aib. (2025, February 21). _Introducing AIBrix: A Scalable, Cost-Effective Control Plane for vLLM_. VLLM Blog; AIBrix Team. [https://blog.vllm.ai/2025/02/21/aibrix-release.html](https://blog.vllm.ai/2025/02/21/aibrix-release.html)

‌_LMCache/LMCache: Supercharge Your LLM with the Fastest KV Cache Layer_. (2025, August 3). GitHub. [https://github.com/LMCache/LMCache](https://github.com/LMCache/LMCache)

_Modular: MAX 24.3 - Introducing MAX Engine Extensibility_. (2024). Modular.com. [https://www.modular.com/blog/max-24-3-introducing-max-engine-extensibility](https://www.modular.com/blog/max-24-3-introducing-max-engine-extensibility)

All images are created by the author, if not otherwise stated.