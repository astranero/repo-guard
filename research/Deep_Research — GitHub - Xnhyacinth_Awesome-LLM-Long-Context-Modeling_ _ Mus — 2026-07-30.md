---
title: "GitHub - Xnhyacinth/Awesome-LLM-Long-Context-Modeling: 📰 Must-read papers and blogs on LLM based Long Context Modeling 🔥"
type: source
created: "2026-07-30T06:29:19.332760"
source: "https://github.com/Xnhyacinth/Awesome-LLM-Long-Context-Modeling"
word_count: 44218
tags: [research-source, web]
anchor_id: "d2b799f67"
---
Skip to content
Navigation Menu
Platform
Solutions
Resources
Open Source
Enterprise
Pricing
Sign in
Sign up
Xnhyacinth
/
Awesome-LLM-Long-Context-Modeling
Public
Notifications
Fork 101
 Star 2.1k
Code
Issues
Pull requests
Actions
Projects
Security and quality
Insights
main
1 Branch
0 Tags
Code
Folders and files
Name	Last commit message	Last commit date

Latest commit
Xnhyacinth
and
cursoragent
2026.07.27
6c20d60
 · 
History
370 Commits


.github/workflows
	
20260320
	


.DS_Store
	
2026-03-24
	


.gitignore
	
docs: refine long-context taxonomy and metadata
	


.markdownlint.json
	
20250829
	


CITATION.cff
	
docs: refine long-context taxonomy and metadata
	


CLAUDE.md
	
docs: update recent paper entries
	


CONTRIBUTING.md
	
docs: refine long-context taxonomy and metadata
	


LICENSE
	
check
	


README.md
	
2026.07.27
	
Repository files navigation
README
Contributing
MIT license
Large Language Model Based Long Context Modeling Papers and Blogs

📝 Survey Paper | 📄 Paper List | 📚 Notes | ⭐ GitHub

This repository curates papers and blogs on long-context language modeling, covering surveys; efficient attention; KV-cache optimization; recurrent transformers and state-space models; position encoding & length extrapolation; long-context training; long-term memory; retrieval-augmented generation; in-context learning; context and model compression; long reasoning (long CoT); long video & image; long-horizon agents; long-text generation; inference acceleration; benchmarks & evaluation; and technical reports.

🔥 Must-read papers for LLM-based Long Context Modeling.

🔥⚡🔥 Thanks for all the great contributors on GitHub!

🚀🤝🚀 I have the privilege of joining [LCLM-Horizon] and collaborating with them on providing a very complete and comprehensive scholarly survey (A Comprehensive Survey on Long Context Language Modeling) and repository (A-Comprehensive-Survey-For-Long-Context-Language-Modeling) dedicated to Long Context Language Modeling. I look forward to collaborating with them to advance research and deepen understanding in this area!

Taxonomy at a glance

If you find our repository and survey useful for your research, please consider citing the following paper:

@article{liu2025comprehensive,
  title={A Comprehensive Survey on Long Context Language Modeling},
  author={Liu, Jiaheng and Zhu, Dawei and Bai, Zhiqi and He, Yancheng and Liao, Huanxuan and Que, Haoran and Wang, Zekun and Zhang, Chenchen and Zhang, Ge and Zhang, Jiebin and others},
  journal={arXiv preprint arXiv:2503.17407},
  year={2025}
}
Contents
Large Language Model Based Long Context Modeling Papers and Blogs
Contents
📢 News
Week Papers
Month Papers
📜 Papers
1. Survey Papers
1.1 General Long-Context Surveys
1.2 Efficient Attention / KV-Cache Surveys
1.3 Long Video / Multimodal Surveys
1.4 Reasoning / Long CoT Surveys
2. Efficient Attention
2.1 Sparse Attention
2.2 Linear Attention
2.3 Memory / IO-Aware Kernels
2.4 Latent / Alternative Attention
3. KV-Cache Optimization
3.1 Eviction / Selection
3.2 Quantization / Compression
3.3 Offloading / Hierarchical Cache
3.4 Architectural KV Reduction & Cache Sharing
4. Recurrent Transformers
5. State Space Models & Hybrids
6. Position Encoding & Length Extrapolation
6.1 Positional Encoding Variants
6.2 YaRN / NTK / Position Interpolation
6.3 Length Extrapolation & Inference-Time Context Extension
7. Long-Context Training
7.1 Continual Pretraining / Long-SFT
7.2 Adaptation & RL for Long Context
8. Long-Term Memory
8.1 Dialogue & Persona Memory
8.2 Parametric, Augmented & Hierarchical Memory
8.3 Agentic & Working Memory
9. Retrieval-Augmented Generation
9.1 Long-Document QA & Iterative Reasoning RAG
9.2 Long-Context vs RAG: Comparison & Hybrid
9.3 Memory-Augmented RAG
9.4 RAG Pipelines: Chunk Caches & KV Reuse
9.5 Retriever, Indexing & RAG Optimization
9.6 RAG Surveys & Evaluation
10. In-Context Learning (Many-shot / Long-ICL)
11. Context Compression
11.1 Token / Prompt Compression
12. Model Compression for Long Context
12.1 Quantization
12.2 Distillation / Pruning
13. Long Reasoning (Long CoT)
13.1 Efficient Long CoT: Compression, Budgeting & Early Exit
13.2 Policy / Reward Optimization for Long Reasoning
13.3 Test-time Scaling
13.4 Latent & Multimodal Reasoning
13.5 Long-CoT Training, Distillation & Analysis
14. Long Video & Image
14.1 Offline Long Video Understanding
14.2 Streaming / Online Video
14.3 Frame / Token Selection & Visual Compression
14.4 Long Document & Image OCR
14.5 Vision-Language-Action & Embodied Long Horizon
14.6 Long Video Generation
15. Long-Horizon Agents
15.1 General Long-Horizon Agents
15.2 Video-Centric Agents
16. Long-form Text Generation
16.1 Planning & Long-Form Writing
16.2 Training / Preference / RL for Long Generation
17. Inference Acceleration & Serving
17.1 Speculative & Parallel Decoding
17.2 Quantization-Aware Long-Context Inference
17.3 Prefill & Sparse Attention Acceleration
17.4 System & Serving Optimization
18. Benchmarks & Evaluation
18.1 Long-Context LLM Benchmarks
18.2 Long-Context Multimodal & Video Benchmarks
18.3 Agentic Long-Horizon Benchmarks
18.4 Long Reasoning / Long Generation Benchmarks
19. Technical Reports (Long-Context Models)
20. Blogs & Tutorials
Acknowledgements
Contributors
Star History
📢 News
Week Papers

[2026.07.24]

Paper: HiKV: Hierarchical Importance-Aware KV Cache with Hardware Acceleration for LLM Decoding
Paper: RIS-Kernel: A Model-Agnostic Architecture for Long-Context LLM Inference via Sparse Attention

[2026.07.23]

Paper: Parameter-free Adaptive Sparse Attention via Compression-Based Content Selection
Paper: Learning What Matters: Supervising Sparse Attention Routing with Causal Evidence Sets
Paper: AttriMem: Attribution-Guided Process Feedback for Agent Memory Learning
Paper: Streaming Multi-Agent Autoregressive Diffusion Model with World State Registers
Paper: Closing the Loop: Training-Free Revisit Consistency for Autoregressive Generative Rendering
Paper: SANA-Video 2.0: Hybrid Linear Attention with Attention Residuals for Efficient Video Generation
Paper: Agentic Context Management: Solving Agent Memory and Cost by Treating Them as Lifecycle and Architecture Problems
Paper: MemTools: A Unified Research Framework for Interoperable Agent Memory
Paper: Delivery, Not Storage: Cue-Anchored Working Memory as a Harness Property for Coding Agents

[2026.07.22]

Paper: ArbiGraph: Arbitrarily Scalable Verifiable Task Graphs for Evaluating Context Management
Paper: SLPO: Scaling Latent Reasoning via a Surrogate Policy
Paper: Self Gradient Forcing: Native Long Video Extrapolation
Paper: JANUS: Foreseeing Latent Risk for Long-Horizon Agent Safety
Paper: PRO-LONG: Programmatic Memory Enables Long-Horizon Reasoning

[2026.07.21]

Paper: ABot-World-0: Infinite Interactive World Rollout on a Single Desktop GPU
Paper: FilmWorld: Agentic Novel-to-Film Generation through Dynamic Cinematic World Modeling

[2026.07.20]

Paper: C$^2$KV: Compressed and Composable KV Cache Reuse for Efficient LLM Inference
Paper: Is Progressive Disclosure All You Need for Long-Context Agents?
Paper: AlayaWorld: Interactive Long-Horizon World Modeling -- Full Technical Report
Paper: Surprise Forcing: What to Remember, When to Skip in Long Video Generation
Paper: ConsiSpace: Learning Geometric Consistency Matters for Video Spatial Reasoning
Paper: FlashRT: Agent Harness for Guiding Agents to Deploy Real-Time Multimodal Applications
Paper: How Agent Skills Fail under Long Contexts: A White-Box Study in Code Auditing

[2026.07.19]

Paper: TimeLens2: Generalist Video Temporal Grounding with Multimodal LLMs
Paper: EvolvingWorld: An Open-Schema Framework for Co-Evolving Role-Play Agents and World Model in Interactive Literary World

[2026.07.18]

Paper: From Memory to Skills: Evidence-Grounded Co-Evolution Governance for Long-Horizon LLM Agents

[2026.07.17]

Paper: SlotMem: Character-Addressable Internal Memory for Narrative Long Video Generation
Paper: FVAttn: Adaptive Sparse Attention with Runtime Load Balancing for Video Generation
Paper: Audio-Visual Flamingo: Open Audio-Visual Intelligence for Long and Complex Videos
Paper: Recursive Harness Self-Improvement
Paper: ToolVerse: Unlocking Massive Environments and Long-Horizon Tasks for Agentic Reinforcement Learning
Paper: DSWorld: A Data Science World Model for Efficient Autonomous Agents

[2026.07.16]

Paper: VideoChat3: Fully Open Video MLLM for Efficient and Generalist Video Understanding
Paper: LongStraw: Long-Context RL Beyond 2M Tokens under a Fixed GPU Budget
Paper: Long-Context Fine-Tuning with Limited VRAM

[2026.07.15]

Paper: Self-Evolving Agent Harnesses via Gated Semantic Quality-Diversity
Paper: Smarter and Cheaper at Once: Byte-Exact KV-Cache Grafting Turns a Frozen Small Model into a Verified-Knowledge Flywheel

[2026.07.14]

Paper: ReflectWorld-MM: An Entity-Oriented Multimodal Memory System for Open-Ended Video Streams
Paper: Harness Handbook: Making Evolving Agent Harnesses Readable,Navigable, and Editable
Paper: MemoHarness: Agent Harnesses That Learn from Experience
Paper: Oracle Agent Memory as an Enterprise Memory Substrate for Long-Horizon AI Agents
Paper: MemOps: Benchmarking Lifecycle Memory Operations in Long-Horizon Conversations
Paper: VisCo: Leveraging Large Language Models as Intrinsic Encoders for Visual Token Compression
Paper: FOLIO: Focused Semantic Memory for Streaming Video Understanding

[2026.07.13]

Paper: Vinci2: Providing Proactive Assistance in Continuous Egocentric Videos
Paper: LightMem-Ego: Your AI Memory for Everyday Life
Paper: ToFu: A White-Box, Token-Efficient Agent Harness for Researchers
Paper: StructAgent: Harness Long-horizon Digital Agents with Unified Causal Structure
Paper: SLVMBench: Skill Learning from Video Memory
Month Papers
Month Papers
📜 Papers

You can directly click on the title to jump to the corresponding PDF link location

1. Survey Papers
1.1 General Long-Context Surveys

A Survey on Long Text Modeling with Transformers. Zican Dong, Tianyi Tang, Lunyi Li, Wayne Xin Zhao. Arxiv 2023.

Neural Natural Language Processing for Long Texts: A Survey of the State-of-the-Art. Dimitrios Tsirmpas, Ioannis Gkionis, Ioannis Mademlis, Georgios Papadopoulos. Arxiv 2023.

Advancing Transformer Architecture in Long-Context Large Language Models: A Comprehensive Survey. Yunpeng Huang, Jingwei Xu, Zixu Jiang, Junyu Lai, Zenan Li, Yuan Yao, Taolue Chen, Lijuan Yang, Zhou Xin, Xiaoxing Ma. Arxiv 2023.

Length Extrapolation of Transformers: A Survey from the Perspective of Position Encoding. Liang Zhao, Xiaocheng Feng, Xiachong Feng, Bing Qin, Ting Liu. Arxiv 2024.

The What, Why, and How of Context Length Extension Techniques in Large Language Models -- A Detailed Survey. Saurav Pawar, S.M Towhidul Islam Tonmoy, S M Mehedi Zaman, Vinija Jain, Aman Chadha, Amitava Das. Arxiv 2024.

Thus Spake Long-Context Large Language Model. Xiaoran Liu, Ruixiao Li, Mianqiu Huang, Zhigeng Liu, Yuerong Song, Qipeng Guo, Siyang He, Qiqi Wang, Linlin Li, Qun Liu, Yaqian Zhou, Xuanjing Huang, Xipeng Qiu. Arxiv 2025.

A Comprehensive Survey on Long Context Language Modeling. Jiaheng Liu, Dawei Zhu, Zhiqi Bai, Yancheng He, Huanxuan Liao, Haoran Que, Zekun Wang, Chenchen Zhang, Ge Zhang, Jiebin Zhang, Yuanxing Zhang, Zhuo Chen, Hangyu Guo, Shilong Li, Ziqiang Liu, Yong Shan, Yifan Song, Jiayi Tian, Wenhao Wu, Zhejian Zhou, Ruijie Zhu, Junlan Feng, Yang Gao, Shizhu He, Zhoujun Li, Tianyu Liu, Fanyu Meng, Wenbo Su, Yingshui Tan, Zili Wang, Jian Yang, Wei Ye, Bo Zheng, Wangchunshu Zhou, Wenhao Huang, Sujian Li, Zhaoxiang Zhang. Arxiv 2025.

A Survey on Transformer Context Extension: Approaches and Evaluation. Yijun Liu, Jinzheng Yu, Yang Xu, Zhongyang Li, Qingfu Zhu. Arxiv 2025.

1.2 Efficient Attention / KV-Cache Surveys

Efficient Transformers: A Survey. Yi Tay, Mostafa Dehghani, Dara Bahri, Donald Metzler. Arxiv 2022.

A Survey on Efficient Inference for Large Language Models. Zixuan Zhou, Xuefei Ning, Ke Hong, Tianyu Fu, Jiaming Xu, Shiyao Li, Yuming Lou, Luning Wang, Zhihang Yuan, Xiuhong Li, Shengen Yan, Guohao Dai, Xiao-Ping Zhang, Yuhan Dong, Yu Wang. Arxiv 2024.

The CAP Principle for LLM Serving: A Survey of Long-Context Large Language Model Serving. Pai Zeng, Zhenyu Ning, Jieru Zhao, Weihao Cui, Mengwei Xu, Liwei Guo, Xusheng Chen, Yizhou Shan. Arxiv 2024.

Keep the Cost Down: A Review on Methods to Optimize LLM' s KV-Cache Consumption. Luohe Shi, Hongyi Zhang, Yao Yao, Zuchao Li, Hai Zhao. Arxiv 2024.

A Survey on Large Language Model Acceleration based on KV Cache Management. Haoyang Li, Yiming Li, Anxin Tian, Tianhao Tang, Zhanchao Xu, Xuejia Chen, Nicole Hu, Wei Dong, Qing Li, Lei Chen. Arxiv 2024.

Key, Value, Compress: A Systematic Exploration of KV Cache Compression Techniques. Neusha Javidnia, Bita Darvish Rouhani, Farinaz Koushanfar. Arxiv 2025.

A Survey on Inference Engines for Large Language Models: Perspectives on Optimization and Efficiency. Sihyeong Park, Sungryeol Jeon, Chaelyn Lee, Seokhun Jeon, Byung-Soo Kim, Jemin Lee. Arxiv 2025.

Shifting AI Efficiency From Model-Centric to Data-Centric Compression. Xuyang Liu, Zichen Wen, Shaobo Wang, Junjie Chen, Zhishan Tao, Yubo Wang, Xiangqi Jin, Chang Zou, Yiyu Wang, Chenfei Liao, Xu Zheng, Honggang Chen, Weijia Li, Xuming Hu, Conghui He, Linfeng Zhang. Arxiv 2025.

Speed Always Wins: A Survey on Efficient Architectures for Large Language Models. Weigao Sun, Jiaxi Hu, Yucheng Zhou, Jusen Du, Disen Lan, Kexin Wang, Tong Zhu, Xiaoye Qu, Yu Zhang, Xiaoyu Mo, Daizong Liu, Yuxuan Liang, Wenliang Chen, Guoqi Li, Yu Cheng. Arxiv 2025.

Speed Always Wins II: A Survey on Efficient Architectures for Large Language Models. Xinda Jia, Jinpeng Li, Zezhong Wang, Jingjing Li, Xingshan Zeng, Yasheng Wang, Weinan Zhang, Yong Yu, Weiwen Liu. Arxiv 2025.

L2M: Mutual Information Scaling Law for Long-Context Language Modeling. Zhuo Chen, Oriol Mayné i Comas, Zhuotao Jin, Di Luo, Marin Soljačić. Arxiv 2025.

Linear Attention Architectures: Mechanisms, Trade-offs, and Cross-Layer Routing. Tommaso Cerruti, Tim Rieder, George Rowlands, Lingfeng Jin, Imanol Schlag. Arxiv 2026.

On Subquadratic Architectures: From Applications to Principles. Anamaria-Roberta Hartl, Levente Zólyomi, David Stap, Pieter-Jan Hoedt, Niklas Schmidinger, Lukas Hauzenberger, Sebastian Böck, Günter Klambauer, Sepp Hochreiter. Arxiv 2026.

1.3 Long Video / Multimodal Surveys

A Survey on Mamba Architecture for Vision Applications. Fady Ibrahim, Guangjun Liu, Guanghui Wang. Arxiv 2025.

Explain Before You Answer: A Survey on Compositional Visual Reasoning. Fucai Ke, Joy Hsu, Zhixi Cai, Zixian Ma, Xin Zheng, Xindi Wu, Sukai Huang, Weiqing Wang, Pari Delir Haghighi, Gholamreza Haffari, Ranjay Krishna, Jiajun Wu, Hamid Rezatofighi. Arxiv 2025.

Video-LMM Post-Training: A Deep Dive into Video Reasoning with Large Multimodal Models. Yolo Yunlong Tang, Jing Bi, Pinxin Liu, Zhenyu Pan, Zhangyun Tan, Qianxiang Shen, Jiani Liu, Hang Hua, Junjia Guo, Yunzhong Xiao, Chao Huang, Zhiyuan Wang, Susan Liang, Xinyi Liu, Yizhi Song, Yuhe Nie, Jia-Xing Zhong, Bozheng Li, Daiqing Qi, Ziyun Zeng, Ali Vosoughi, Luchuan Song, Zeliang Zhang, Daiki Shimada, Han Liu, Jiebo Luo, Chenliang Xu. Arxiv 2025.

1.4 Reasoning / Long CoT Surveys

Towards Reasoning Era: A Survey of Long Chain-of-Thought for Reasoning Large Language Models. Qiguang Chen, Libo Qin, Jinhao Liu, Dengyun Peng, Jiannan Guan, Peng Wang, Mengkang Hu, Yuhang Zhou, Te Gao, Wanxiang Che. Arxiv 2025.

Stop Overthinking: A Survey on Efficient Reasoning for Large Language Models. Yang Sui, Yu-Neng Chuang, Guanchu Wang, Jiamu Zhang, Tianyi Zhang, Jiayi Yuan, Hongyi Liu, Andrew Wen, Shaochen Zhong, Hanjie Chen, Xia Hu. Arxiv 2025.

A Survey of Efficient Reasoning for Large Reasoning Models: Language, Multimodality, and Beyond. Xiaoye Qu, Yafu Li, Zhaochen Su, Weigao Sun, Jianhao Yan, Dongrui Liu, Ganqu Cui, Daizong Liu, Shuxian Liang, Junxian He, Peng Li, Wei Wei, Jing Shao, Chaochao Lu, Yue Zhang, Xian-Sheng Hua, Bowen Zhou, Yu Cheng. Arxiv 2025.

Harnessing the Reasoning Economy: A Survey of Efficient Reasoning for Large Language Models. Rui Wang, Hongru Wang, Boyang Xue, Jianhui Pang, Shudong Liu, Yi Chen, Jiahao Qiu, Derek Fai Wong, Heng Ji, Kam-Fai Wong. Arxiv 2025.

Efficient Inference for Large Reasoning Models: A Survey. Yue Liu, Jiaying Wu, Yufei He, Hongcheng Gao, Hongyu Chen, Baolong Bi, Jiaheng Zhang, Zhiqi Huang, Bryan Hooi. Arxiv 2025.

2. Efficient Attention
2.1 Sparse Attention

Generating Long Sequences with Sparse Transformers. Rewon Child, Scott Gray, Alec Radford, Ilya Sutskever. Arxiv 2019.

Blockwise selfattention for long document understanding. Jiezhong Qiu, Hao Ma, Omer Levy, Wen-tau Yih, Sinong Wang, Jie Tang. EMNLP 2020.

Longformer: The Long-Document Transformer. Iz Beltagy, Matthew E. Peters, Arman Cohan. Arxiv 2020.

ETC: Encoding Long and Structured Inputs in Transformers. Joshua Ainslie, Santiago Ontanon, Chris Alberti, Vaclav Cvicek, Zachary Fisher, Philip Pham, Anirudh Ravula, Sumit Sanghai, Qifan Wang, Li Yang. EMNLP 2020.

Big Bird: Transformers for Longer Sequences. Manzil Zaheer, Guru Guruganesh, Kumar Avinava Dubey, Joshua Ainslie, Chris Alberti, Santiago Ontanon, Philip Pham, Anirudh Ravula, Qifan Wang, Li Yang, Amr Ahmed. NeurIPS 2020.

Reformer: The efficient transformer. Nikita Kitaev, Łukasz Kaiser, Anselm Levskaya. ICLR 2020.

Sparse Sinkhorn Attention. Yi Tay, Dara Bahri, Liu Yang, Donald Metzler, Da-Cheng Juan. ICML 2020.

Sparse and continuous attention mechanisms. André F. T. Martins, António Farinhas, Marcos Treviso, Vlad Niculae, Pedro M. Q. Aguiar, Mário A. T. Figueiredo. NIPS 2020.

Efficient Content-Based Sparse Attention with Routing Transformers. Aurko Roy, Mohammad Saffar, Ashish Vaswani, David Grangier. TACL 2021.

LongT5: Efficient text-to-text transformer for long sequences. Mandy Guo, Joshua Ainslie, David Uthus, Santiago Ontanon, Jianmo Ni, Yun-Hsuan Sung, Yinfei Yang. NAACL 2022.

Efficient Long-Text Understanding with Short-Text Models. Maor Ivgi, Uri Shaham, Jonathan Berant. TACL 2023.

Parallel Context Windows for Large Language Models. Nir Ratner, Yoav Levine, Yonatan Belinkov, Ori Ram, Inbal Magar, Omri Abend, Ehud Karpas, Amnon Shashua, Kevin Leyton-Brown, Yoav Shoham. ACL 2023.

Unlimiformer: Long-Range Transformers with Unlimited Length Input. Amanda Bertsch, Uri Alon, Graham Neubig, Matthew R. Gormley. Arxiv 2023.

Landmark Attention: Random-Access Infinite Context Length for Transformers. Amirkeivan Mohtashami, Martin Jaggi Arxiv 2023.

LONGNET: Scaling Transformers to 1,000,000,000 Tokens. Jiayu Ding, Shuming Ma, Li Dong, Xingxing Zhang, Shaohan Huang, Wenhui Wang, Nanning Zheng, Furu Wei. Arxiv 2023.

MEGABYTE: Predicting Million-byte Sequences with Multiscale Transformers. Lili Yu, Dániel Simig, Colin Flaherty, Armen Aghajanyan, Luke Zettlemoyer, Mike Lewis. Arxiv 2023.

Dynamic Context Pruning for Efficient and Interpretable Autoregressive Transformers. Sotiris Anagnostidis, Dario Pavllo, Luca Biggio, Lorenzo Noci, Aurelien Lucchi, Thomas Hofmann. Arxiv 2023.

Long-range Language Modeling with Self-retrieval. Ohad Rubin, Jonathan Berant. Arxiv 2023.

Max-Margin Token Selection in Attention Mechanism. Davoud Ataee Tarzanagh, Yingcong Li, Xuechen Zhang, Samet Oymak. Arxiv 2023.

Chunk, Align, Select: A Simple Long-sequence Processing Method for Transformers. Jiawen Xie, Pengyu Cheng, Xiao Liang, Yong Dai, Nan Du. Arxiv 2023.

Sparse Token Transformer with Attention Back Tracking. Heejun Lee, Minki Kang, Youngwan Lee, Sung Ju Hwang. ICLR 2023.

Empower Your Model with Longer and Better Context Comprehension. YiFei Gao, Lei Wang, Jun Fang, Longhua Hu, Jun Cheng. Arxiv 2023.

Efficient Streaming Language Models with Attention Sinks. Guangxuan Xiao, Yuandong Tian, Beidi Chen, Song Han, Mike Lewis. Arxiv 2023.

HyperAttention: Long-context Attention in Near-Linear Time. Insu Han, Rajesh Jayaram, Amin Karbasi, Vahab Mirrokni, David P. Woodruff, Amir Zandieh. Arxiv 2023.

Fovea Transformer: Efficient Long-Context Modeling with Structured Fine-to-Coarse Attention. Ziwei He,Jian Yuan,Le Zhou,Jingwen Leng,Bo Jiang. Arxiv 2023.

LongHeads: Multi-Head Attention is Secretly a Long Context Processor. Yi Lu, Xin Zhou, Wei He, Jun Zhao, Tao Ji, Tao Gui, Qi Zhang, Xuanjing Huang. Arxiv 2024.

Zebra: Extending Context Window with Layerwise Grouped Local-Global Attention. Kaiqiang Song, Xiaoyang Wang, Sangwoo Cho, Xiaoman Pan, Dong Yu. Arxiv 2023.

Sequence can Secretly Tell You What to Discard. Jincheng Dai, Zhuowei Huang, Haiyun Jiang, Chen Chen, Deng Cai, Wei Bi, Shuming Shi. Arxiv 2024.

SinkLoRA: Enhanced Efficiency and Chat Capabilities for Long-Context Large Language Models. Hengyu Zhang. Arxiv 2024.

HiP Attention: Sparse Sub-Quadratic Attention with Hierarchical Attention Pruning. Heejun Lee, Geon Park, Youngwan Lee, Jina Kim, Wonyoung Jeong, Myeongjae Jeon, Sung Ju Hwang. Arxiv 2024.

Taking a Deep Breath: Enhancing Language Modeling of Large Language Models with Sentinel Tokens. Weiyao Luo, Suncong Zheng, Heming Xia, Weikang Wang, Yan Lei, Tianyu Liu, Shuang Chen, Zhifang Sui. Arxiv 2024.

MoA: Mixture of Sparse Attention for Automatic Large Language Model Compression. Weiyao Luo, Suncong Zheng, Heming Xia, Weikang Wang, Yan Lei, Tianyu Liu, Shuang Chen, Zhifang Sui. Arxiv 2024.

Sparser is Faster and Less is More: Efficient Sparse Attention for Long-Range Transformers. Chao Lou, Zixia Jia, Zilong Zheng, Kewei Tu. Arxiv 2024.

Near-Lossless Acceleration of Long Context LLM Inference with Adaptive Structured Sparse Attention. Qianchao Zhu, Jiangfei Duan, Chang Chen, Siran Liu, Xiuhong Li, Guanyu Feng, Xin Lv, Huanqi Cao, Xiao Chuanfu, Xingcheng Zhang, Dahua Lin, Chao Yang. Arxiv 2024.

Weighted Grouped Query Attention in Transformers. Sai Sena Chinnakonduru, Astarag Mohapatra. Arxiv 2024.

Selective Attention Improves Transformer. Yaniv Leviathan, Matan Kalman, Yossi Matias. Arxiv 2024.

TidalDecode: Fast and Accurate LLM Decoding with Position Persistent Sparse Attention. Lijie Yang, Zhihao Zhang, Zhuofu Chen, Zikun Li, Zhihao Jia. Arxiv 2024.

FltLM: An Intergrated Long-Context Large Language Model for Effective Context Filtering and Understanding. Jingyang Deng, Zhengyang Shen, Boyang Wang, Lixin Su, Suqi Cheng, Ying Nie, Junfeng Wang, Dawei Yin, Jinwen Ma. Arxiv 2024.

Beyond Linear Approximations: A Novel Pruning Approach for Attention Matrix. Yingyu Liang, Jiangxuan Long, Zhenmei Shi, Zhao Song, Yufa Zhou. Arxiv 2024.

Extra Global Attention Designation Using Keyword Detection in Sparse Transformer Architectures. Evan Lucas, Dylan Kangas, Timothy C Havens. Arxiv 2024.

SeerAttention: Learning Intrinsic Sparse Attention in Your LLMs. Yizhao Gao, Zhichen Zeng, Dayou Du, Shijie Cao, Hayden Kwok-Hay So, Ting Cao, Fan Yang, Mao Yang. Arxiv 2024.

Selective Attention: Enhancing Transformer through Principled Context Control. Xuechen Zhang, Xiangyu Chang, Mingchen Li, Amit Roy-Chowdhury, Jiasi Chen, Samet Oymak. NeurIPS 2024.

Core Context Aware Attention for Long Context Language Modeling. Yaofo Chen, Zeng You, Shuhai Zhang, Haokun Li, Yirui Li, Yaowei Wang, Mingkui Tan. Arxiv 2024.

Inference-time sparse attention with asymmetric indexing. Pierre-Emmanuel Mazaré, Gergely Szilvasy, Maria Lomeli, Francisco Massa, Naila Murray, Hervé Jégou, Matthijs Douze. Arxiv 2025.

Top-Theta Attention: Sparsifying Transformers by Compensated Thresholding. Konstantin Berestizshevsky, Renzo Andri, Lukas Cavigelli. Arxiv 2025.

MoBA: Mixture of Block Attention for Long-Context LLMs. Enzhe Lu, Zhejun Jiang, Jingyuan Liu, Yulun Du, Tao Jiang, Chao Hong, Shaowei Liu, Weiran He, Enming Yuan, Yuzhi Wang, Zhiqi Huang, Huan Yuan, Suting Xu, Xinran Xu, Guokun Lai, Yanru Chen, Huabin Zheng, Junjie Yan, Jianlin Su, Yuxin Wu, Neo Y. Zhang, Zhilin Yang, Xinyu Zhou, Mingxing Zhang, Jiezhong Qiu. Arxiv 2025.

Native Sparse Attention: Hardware-Aligned and Natively Trainable Sparse Attention. Jingyang Yuan, Huazuo Gao, Damai Dai, Junyu Luo, Liang Zhao, Zhengyan Zhang, Zhenda Xie, Y. X. Wei, Lean Wang, Zhiping Xiao, Yuqing Wang, Chong Ruan, Ming Zhang, Wenfeng Liang, Wangding Zeng. Arxiv 2025.

Neural Attention Search. Difan Deng, Marius Lindauer. Arxiv 2025.

PowerAttention: Exponentially Scaling of Receptive Fields for Effective Sparse Attention. Lida Chen, Dong Xu, Chenxin An, Xintao Wang, Yikai Zhang, Jiangjie Chen, Zujie Liang, Feng Wei, Jiaqing Liang, Yanghua Xiao, Wei Wang. Arxiv 2025.

Cost-Optimal Grouped-Query Attention for Long-Context LLMs. Yingfa Chen, Yutong Wu, Xu Han, Zhiyuan Liu, Maosong Sun. Arxiv 2025.

OmniKV: Dynamic Context Selection for Efficient Long-Context LLMs Jitai Hao, Yuke Zhu, Tian Wang, Jun Yu, Xin Xin, Bo Zheng, Zhaochun Ren, Sheng Guo. ICLR 2025.

XAttention: Block Sparse Attention with Antidiagonal Scoring. Ruyi Xu, Guangxuan Xiao, Haofeng Huang, Junxian Guo, Song Han. Arxiv 2025.

The Sparse Frontier: Sparse Attention Trade-offs in Transformer LLMs. Piotr Nawrot, Robert Li, Renjie Huang, Sebastian Ruder, Kelly Marchisio, Edoardo M. Ponti. Arxiv 2025.

Mixture of Sparse Attention: Content-Based Learnable Sparse Attention via Expert-Choice Routing. Piotr Piękos, Róbert Csordás, Jürgen Schmidhuber. Arxiv 2025.

Multi-head Temporal Latent Attention. Keqi Deng, Philip C. Woodland. Arxiv 2025.

Scale-invariant Attention. Ben Anson, Xi Wang, Laurence Aitchison. Arxiv 2025.

SageAttention2++: A More Efficient Implementation of SageAttention2. Jintao Zhang, Xiaoming Xu, Jia Wei, Haofeng Huang, Pengle Zhang, Chendong Xiang, Jun Zhu, Jianfei Chen. Arxiv 2025.

HATA: Trainable and Hardware-Efficient Hash-Aware Top-k Attention for Scalable Large Model Inference. Ping Gong, Jiawei Yi, Shengnan Wang, Juncheng Zhang, Zewen Jin, Ouxiang Zhou, Ruibo Liu, Guanbin Xu, Youhui Bai, Bowen Ye, Kun Yuan, Tong Yang, Gong Zhang, Renhai Chen, Feng Wu, Cheng Li. Arxiv 2025.

Rectified Sparse Attention. Yutao Sun, Tianzhu Ye, Li Dong, Yuqing Xia, Jian Chen, Yizhao Gao, Shijie Cao, Jianyong Wang, Furu Wei. Arxiv 2025.

SeerAttention-R: Sparse Attention Adaptation for Long Reasoning. Yizhao Gao, Shuming Guo, Shijie Cao, Yuqing Xia, Yu Cheng, Lei Wang, Lingxiao Ma, Yutao Sun, Tianzhu Ye, Li Dong, Hayden Kwok-Hay So, Yu Hua, Ting Cao, Fan Yang, Mao Yang. Arxiv 2025.

Lag-Relative Sparse Attention In Long Context Training. Manlai Liang, Wanyi Huang, Mandi Liu, Huaijun Li, Jinlong Li. Arxiv 2025.

DAM: Dynamic Attention Mask for Long-Context Large Language Model Inference Acceleration. Hanzhi Zhang, Heng Fan, Kewei Sha, Yan Huang, Yunhe Feng. Arxiv 2025.

Fast and Simplex: 2-Simplicial Attention in Triton. Aurko Roy, Timothy Chou, Sai Surya Duvvuri, Sijia Chen, Jiecao Yu, Xiaodong Wang, Manzil Zaheer, Rohan Anil. Arxiv 2025.

TriangleMix: A Lossless and Efficient Attention Pattern for Long Context Prefilling. Zhiyuan He, Yike Zhang, Chengruidong Zhang, Huiqiang Jiang, Yuqing Yang, Lili Qiu. Arxiv 2025.

Trainable Dynamic Mask Sparse Attention. Jingze Shi, Yifan Wu, Bingheng Wu, Yiran Peng, Liangdong Wang, Guang Liu, Yuyu Luo. Arxiv 2025.

Less Is More: Training-Free Sparse Attention with Global Locality for Efficient Reasoning. Lijie Yang, Zhihao Zhang, Arti Jain, Shijie Cao, Baihong Yuan, Yiwei Chen, Zhihao Jia, Ravi Netravali. Arxiv 2025.

Elastic Attention: Test-time Adaptive Sparsity Ratios for Efficient Transformers. Zecheng Tang, Quantong Qiu, Yi Yang, Zhiyi Hong, Haiya Xiang, Kebin Liu, Qingqing Dang, Juntao Li, Min Zhang. Arxiv 2026.

HISA: Efficient Hierarchical Indexing for Fine-Grained Sparse Attention. Yufei Xu, Fanxu Meng, Fan Jiang, Yuxuan Wang, Ruijie Zhou, Jiexi Wu, Zhixin Pan, Zhaohui Wang, Xiaojuan Tang, Wenjie Pei, Tongxuan Liu, Di yin, Xing Sun, Muhan Zhang. Arxiv 2026.

Why Attend to Everything? Focus is the Key. Hengshuai Yao, Xing Chen, Ahmed Murtadha, Jin Li, Shuai Shao, Yasin Abbasi Yadkori, Guan Wang, Mingli Yuan, William Chen, Sen Song. Arxiv 2026.

Long-Context Generalization with Sparse Attention. Pavlo Vasylenko, Marcos Treviso, André F. T. Martins. Arxiv 2025.

Erniesparse: Learning hierarchical efficient transformer through regularized self-attention. Yang Liu, Jiaxiang Liu, Li Chen, Yuxiang Lu, Shikun Feng, Zhida Feng, Yu Sun, Hao Tian, Hua Wu, Haifeng Wang. Arxiv 2022.

Scalable-Softmax Is Superior for Attention. Ken M. Nakanishi. Arxiv 2025.

Attention Is All You Need But You Don't Need All Of It For Inference of Large Language Models. Georgy Tyukin, Gbetondji J-S Dovonon, Jean Kaddour, Pasquale Minervini. ICML 2024 TF2M workshop.

Differential Transformer. Tianzhu Ye, Li Dong, Yuqing Xia, Yutao Sun, Yi Zhu, Gao Huang, Furu Wei. Arxiv 2024.

UNIQUE: Universal Top-k Sparse Attention for Training-free Inference and Sparsity-aware Training. Keqi Deng, Shaoshi Ling, Ruchao Fan, Jinyu Li. Arxiv 2026.

MiniMax Sparse Attention. Xunhao Lai, Weiqi Xu, Yufeng Yang, Qiaorui Chen, Yang Xu, Lunbin Zeng, Xiaolong Li, Haohai Sun, Haichao Zhu, Vito Zhang, Jinkai Hu, Jiayao Li, Rui Gao, Zekun Li, Songquan Zhu, Jingkai Zhou, Pengyu Zhao. Arxiv 2026.

COBS: Cumulant Order Block Sparse Attention. Alexander Tian, Aditya Ghai, Sanjit Neelam, Zaal Vasania, Akshay Mishra. Arxiv 2026.

Hierarchical Sparse Attention Done Right: Toward Infinite Context Modeling. Xiang Hu, Xinyu Wei, Hao Gu, Minshen Zhang, Tian Liang, Huayang Li, Lei Zhu, Yan Wang, Sirui Han, Yushi Bai, Kewei Tu, Haitao Mi, Leo Liang. Arxiv 2026.

You Only Index Once: Cross-Layer Sparse Attention with Shared Routing. Yutao Sun, Yanqi Zhang, Li Dong, Jianyong Wang, Furu Wei. Arxiv 2026.

Augmenting Attention with Exponentially Decaying Memory Improves Query-Aware KV Sparsity. Xiuying Wei, Caglar Gulcehre. Arxiv 2026.

AB-Sparse: Sparse Attention with Adaptive Block Size for Accurate and Efficient Long-Context Inference. Di Liu, Ruitian Wang, Chen Chen, Mingliang Gong, Yongjie Yuan, Han Zhao, Yu Feng, Quan Chen, Minyi Guo. Arxiv 2026.

MISA: Mixture of Indexer Sparse Attention for Long-Context LLM Inference. Ruijie Zhou, Fanxu Meng, Yufei Xu, Tongxuan Liu, Guangming Lu, Muhan Zhang, Wenjie Pei. Arxiv 2026.

LISA: Linear-Indexed Sparse Attention for Efficient Long-Context Reasoning. Yu Zhao, Zekun Zhang, Fan Jiang, Bo Zeng, Linlong Xu, Shimin Shan, Yu Liu, Longyue Wang, Weihua Luo. Arxiv 2026.

RIS-Kernel: A Model-Agnostic Architecture for Long-Context LLM Inference via Sparse Attention. Anderson R. Santos. Arxiv 2026.

Parameter-free Adaptive Sparse Attention via Compression-Based Content Selection. Debarshi Kundu, Swaroop Ghosh, Vasant Honavar. Arxiv 2026.

Learning What Matters: Supervising Sparse Attention Routing with Causal Evidence Sets. Jim Allchin. Arxiv 2026.

ScalingAttention: Discovering Intrinsic Sparse Attention Topology for Video Diffusion Transformers. Ruiliang Zhou, Xuecheng Wu, Kang He, Guangyun Han, Bin Liu, Qinqin Chen, Wende Xu, Qingjie Zhao, Chengru Song. Arxiv 2026.

Flux Attention: Context-Aware Hybrid Attention for Efficient LLMs Inference. Quantong Qiu, Zhiyi Hong, Yi Yang, Haitian Wang, Kebin Liu, Qingqing Dang, Juntao Li, Min Zhang. Arxiv 2026.

AsyncTLS: Efficient Generative LLM Inference with Asynchronous Two-level Sparse Attention. Yuxuan Hu, Jianchao Tan, Jiaqi Zhang, Wen Zan, Pingwei Sun, Yifan Lu, Yerui Sun, Yuchen Xie, Xunliang Cai, Jing Zhang. Arxiv 2026.

MSA: Memory Sparse Attention for Efficient End-to-End Memory Model Scaling to 100M Tokens. Yu Chen, Runkai Chen, Sheng Yi, Xinda Zhao, Xiaohong Li, Jianjin Zhang, Jun Sun, Chuanrui Hu, Yunyun Han, Lidong Bing, Yafeng Deng, Tianqiao Chen. Arxiv 2026.

HySparse: A Hybrid Sparse Attention Architecture with Oracle Token Selection and KV Cache Sharing. Yizhao Gao, Jianyu Wei, Qihao Zhang, Yu Cheng, Shimao Chen, Zhengju Tang, Zihan Jiang, Yifan Song, Hailin Zhang, Liang Zhao, Bo Yang, Gang Wang, Shijie Cao, Fuli Luo. Arxiv 2026.

2.2 Linear Attention

Transformers are RNNs: Fast Autoregressive Transformers with Linear Attention. Angelos Katharopoulos, Apoorv Vyas, Nikolaos Pappas, François Fleuret. ICML 2020.

Learning Fast Algorithms for Linear Transforms Using Butterfly Factorizations. Tri Dao, Albert Gu, Matthew Eichhorn, Atri Rudra, Christopher Ré. Arxiv 2019.

Masked language modeling for proteins via linearly scalable long-context transformers. Krzysztof Choromanski, Valerii Likhosherstov, David Dohan, Xingyou Song, Andreea Gane, Tamas Sarlos, Peter Hawkins, Jared Davis, David Belanger, Lucy Colwell, Adrian Weller. Arxiv 2020.

Rethinking attention with performers. Krzysztof Choromanski, Valerii Likhosherstov, David Dohan, Xingyou Song, Andreea Gane, Tamas Sarlos, Peter Hawkins, Jared Davis, Afroz Mohiuddin, Lukasz Kaiser, David Belanger, Lucy Colwell, Adrian Weller. Arxiv 2020.

Linformer: Self-attention with linear complexity. Sinong Wang, Belinda Z. Li, Madian Khabsa, Han Fang, Hao Ma. Arxiv 2020.

Random Feature Attention. Hao Peng, Nikolaos Pappas, Dani Yogatama, Roy Schwartz, Noah A. Smith, Lingpeng Kong. Arxiv 2021.

Luna: Linear unified nested attention. Xuezhe Ma, Xiang Kong, Sinong Wang, Chunting Zhou, Jonathan May, Hao Ma, Luke Zettlemoyer. Arxiv 2021.

Fnet: Mixing tokens with fourier transforms. James Lee-Thorp, Joshua Ainslie, Ilya Eckstein, Santiago Ontanon. Arxiv 2021.

Gated Linear Attention Transformers with Hardware-Efficient Training. Songlin Yang, Bailin Wang, Yikang Shen, Rameswar Panda, Yoon Kim. Arxiv 2023.

Latent Attention for Linear Time Transformers. Rares Dolga, Marius Cobzarenco, David Barber. Arxiv 2024.

Simple linear attention language models balance the recall-throughput tradeoff. Simran Arora, Sabri Eyuboglu, Michael Zhang, Aman Timalsina, Silas Alberti, Dylan Zinsley, James Zou, Atri Rudra, Christopher Ré. Arxiv 2024.

Linear Attention Sequence Parallelism. Weigao Sun, Zhen Qin, Dong Li, Xuyang Shen, Yu Qiao, Yiran Zhong. Arxiv 2024.

Softmax Attention with Constant Cost per Token. Franz A. Heinsen. Arxiv 2024.

Megalodon: Efficient LLM Pretraining and Inference with Unlimited Context Length. Xuezhe Ma, Xiaomeng Yang, Wenhan Xiong, Beidi Chen, Lili Yu, Hao Zhang, Jonathan May, Luke Zettlemoyer, Omer Levy, Chunting Zhou. Arxiv 2024.

Various Lengths, Constant Speed: Efficient Language Modeling with Lightning Attention. Zhen Qin, Weigao Sun, Dong Li, Xuyang Shen, Weixuan Sun, Yiran Zhong. Arxiv 2024.

Unlocking the Secrets of Linear Complexity Sequence Model from A Unified Perspective. Zhen Qin, Xuyang Shen, Weigao Sun, Dong Li, Stan Birchfield, Richard Hartley, Yiran Zhong. Arxiv 2024.

Attention as an RNN. Leo Feng, Frederick Tung, Hossein Hajimirsadeghi, Mohamed Osama Ahmed, Yoshua Bengio, Greg Mori. Arxiv 2024.

You Only Scan Once: Efficient Multi-dimension Sequential Modeling with LightNet. Zhen Qin, Yuxin Mao, Xuyang Shen, Dong Li, Jing Zhang, Yuchao Dai, Yiran Zhong. Arxiv 2024.

When Linear Attention Meets Autoregressive Decoding: Towards More Effective and Efficient Linearized Large Language Models. Haoran You, Yichao Fu, Zheng Wang, Amir Yazdanbakhsh, Yingyan (Celine)Lin. Arxiv 2024.

Learning to (Learn at Test Time): RNNs with Expressive Hidden States. Yu Sun, Xinhao Li, Karan Dalal, Jiarui Xu, Arjun Vikram, Genghan Zhang, Yann Dubois, Xinlei Chen, Xiaolong Wang, Sanmi Koyejo, Tatsunori Hashimoto, Carlos Guestrin. Arxiv 2024.
       

Gated Slot Attention for Efficient Linear-Time Sequence Modeling. Yu Zhang, Songlin Yang, Ruijie Zhu, Yue Zhang, Leyang Cui, Yiqiao Wang, Bolun Wang, Freda Shi, Bailin Wang, Wei Bi, Peng Zhou, Guohong Fu. Arxiv 2024.

LASP-2: Rethinking Sequence Parallelism for Linear Attention and Its Hybrid. Weigao Sun, Disen Lan, Yiran Zhong, Xiaoye Qu, Yu Cheng. Arxiv 2025.

MoM: Linear Sequence Modeling with Mixture-of-Memories. Jusen Du, Weigao Sun, Disen Lan, Jiaxi Hu, Yu Cheng. Arxiv 2025.

EDiT: Efficient Diffusion Transformers with Linear Compressed Attention. Philipp Becker, Abhinav Mehrotra, Ruchika Chavhan, Malcolm Chadwick, Luca Morreale, Mehdi Noroozi, Alberto Gil Ramos, Sourav Bhattacharya. Arxiv 2025.

LoLA: Low-Rank Linear Attention With Sparse Caching. Luke McDermott, Robert W. Heath Jr., Rahul Parhi. Arxiv 2025.

Every Attention Matters: An Efficient Hybrid Architecture for Long-Context Reasoning. Ling Team, Bin Han, Caizhi Tang, Chen Liang, Donghao Zhang, Fan Yuan, Feng Zhu, Jie Gao, Jingyu Hu, Longfei Li, Meng Li, Mingyang Zhang, Peijie Jiang, Peng Jiao, Qian Zhao, Qingyuan Yang, Wenbo Shen, Xinxing Yang, Yalin Zhang, Yankun Ren, Yao Zhao, Yibo Cao, Yixuan Sun, Yue Zhang, Yuchen Fang, Zibin Lin, Zixuan Cheng, Jun Zhou. Arxiv 2025.

Alleviating Forgetfulness of Linear Attention by Hybrid Sparse Attention and Contextualized Learnable Token Eviction. Mutian He, Philip N. Garner. Arxiv 2025.

MHLA: Restoring Expressivity of Linear Attention via Token-Level Multi-Head. Kewei Zhang, Ye Huang, Yufan Deng, Jincheng Yu, Junsong Chen, Huan Ling, Enze Xie, Daquan Zhou. Arxiv 2026.

TransNormerLLM: A Faster and Better Large Language Model with Improved TransNormer. Zhen Qin, Dong Li, Weigao Sun, Weixuan Sun, Xuyang Shen, Xiaodong Han, Yunshen Wei, Baohong Lv, Xiao Luo, Yu Qiao, Yiran Zhong. Arxiv 2023.

Lightning Attention-2: A Free Lunch for Handling Unlimited Sequence Lengths in Large Language Models. Zhen Qin, Weigao Sun, Dong Li, Xuyang Shen, Weixuan Sun, Yiran Zhong. Arxiv 2024.

Gated DeltaNet-2: Decoupling Erase and Write in Linear Attention. Ali Hatamizadeh, Yejin Choi, Jan Kautz. Arxiv 2026.

Sparse Delta Memory: Scaling the State of Linear RNNs through Sparsity. Loïc Cabannes, Pierre-Emmanuel Mazaré, Gergely Szilvasy, Matthijs Douze, Maria Lomeli, Ilze Amanda Auzina, Justin Carpentier, Gabriel Synnaeve, Hervé Jégou. Arxiv 2026.

A Hippocampus for Linear Attention: An Exact Memory for What the Recurrent State Forgets. Wanyun Cui. Arxiv 2026.

Erase-then-Delta Attention: Decoupling Erase and Write Addresses in Delta-Rule Linear Attention. Xiao Li, Chengruidong Zhang, Hao Luo, Xi Lin, Zekun Wang, Zihan Qiu, Yunfei Mao, Langshi Chen, Man Yuan, Minmin Sun, Huiqiang Jiang, Siqi Zhang, Rui Men, Wei Hu, Gong Cheng, Bo Zheng, Dayiheng Liu, Jingren Zhou. Arxiv 2026.

Taylor-Calibrate: Principled Initialization for Hybrid Linear Attention Distillation. Zhongzhu Zhou, Qingyang Wu, Junxiong Wang, Mayank Mishra, Shuaiwen Leon Song, Ben Athiwaratkun, Chenfeng Xu. Arxiv 2026.

Dynamic Linear Attention. Xin Wang, Hui Shen, Boyuan Zheng, Xueshen Liu, Minkyoung Cho, Zhongwei Wan, Zesen Zhao, Zhuoqing Mao, Shen Yan, Mi Zhang. Arxiv 2026.

Variational Linear Attention: Stable Associative Memory for Long-Context Transformers. Vishal Pandey, Gopal Singh. Arxiv 2026.

Kaczmarz Linear Attention. Jiaxuan Zou, Ruifeng Ren, Yong Liu. Arxiv 2026.

Don't Read Everything: A Curvature-Conditioned Query for Linear Attention. et al.. Arxiv 2026.

Keyless Attention: Value-Space Routing and Value-Only Caching for Efficient Transformers. Xin Gao. Arxiv 2026.

Adaptive Memory Decay for Log-Linear Attention. Yaxita Amin, Helen Zichen Li, Mengfan Zhang, Samet Ayhan. Arxiv 2026.

2.3 Memory / IO-Aware Kernels

Memory- and IO-aware exact attention kernels (FlashAttention family, PagedAttention, RingAttention, blockwise / tree attention) and architectural kernel-level decoding optimizations are collected here.

Blockwise Parallel Transformer for Long Context Large Models. Hao Liu, Pieter Abbeel. Arxiv 2023.

Ring Attention with Blockwise Transformers for Near-Infinite Context. Hao Liu, Matei Zaharia, Pieter Abbeel. Arxiv 2023.

Self-attention Does Not Need O(n^2) Memory. Markus N. Rabe, Charles Staats. Arxiv 2021.

Faster Causal Attention Over Large Sequences Through Sparse Flash Attention. Matteo Pagliardini, Daniele Paliotta, Martin Jaggi, François Fleuret. Arxiv 2023.

FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness. Tri Dao, Daniel Y. Fu, Stefano Ermon, Atri Rudra, Christopher Ré. Arxiv 2022.

FlashAttention-2: Faster Attention with Better Parallelism and Work Partitioning. Tri Dao. Arxiv 2023.

Efficient Memory Management for Large Language Model Serving with PagedAttention. Woosuk Kwon, Zhuohan Li, Siyuan Zhuang, Ying Sheng, Lianmin Zheng, Cody Hao Yu, Joseph E. Gonzalez, Hao Zhang, Ion Stoica. Arxiv 2023.

Fast Transformer Decoding: One Write-Head is All You Need. Noam Shazeer. Arxiv 2019.

FlashAttention-3: Fast and Accurate Attention with Asynchrony and Low-precision. Jay Shah, Ganesh Bikshandi, Ying Zhang, Vijay Thakkar, Pradeep Ramani, Tri Dao. Arxiv 2024.

Tree Attention: Topology-aware Decoding for Long-Context Attention on GPU clusters. Vasudev Shyam, Jonathan Pilault, Emily Shepperd, Quentin Anthony, Beren Millidge. Arxiv 2024.

AdaSplash: Adaptive Sparse Flash Attention. Nuno Gonçalves, Marcos Treviso, André F. T. Martins. Arxiv 2025.

2.4 Latent / Alternative Attention

Tensor Product Attention Is All You Need. Yifan Zhang, Yifeng Liu, Huizhuo Yuan, Zhen Qin, Yang Yuan, Quanquan Gu, Andrew Chi-Chih Yao. Arxiv 2025.

TransMLA: Multi-Head Latent Attention Is All You Need. Fanxu Meng, Zengwei Yao, Muhan Zhang. Arxiv 2025.

Towards Economical Inference: Enabling DeepSeek's Multi-Head Latent Attention in Any Transformer-based LLMs. Tao Ji, Bin Guo, Yuanbin Wu, Qipeng Guo, Lixing Shen, Zhan Chen, Xipeng Qiu, Qi Zhang, Tao Gui. Arxiv 2025.

Latent Multi-Head Attention for Small Language Models. Sushant Mehta, Raj Dandekar, Rajat Dandekar, Sreedath Panat. Arxiv 2025.

Do Transformers Need Three Projections? Systematic Study of QKV Variants. Ali Kayyam, Anusha Madan Gopal, M Anthony Lewis. ICML 2026.

Depth-Attention: Cross-Layer Value Mixing for Language Models. Boyi Zeng, Yiqin Hao, Zitong Wang, Shixiang Song, He Li, Feichen Song, Yifan Liu, Ziwei He, Xinbing Wang, Zhouhan Lin. Arxiv 2026.

3. KV-Cache Optimization
3.1 Eviction / Selection
3.1.1 Attention-Score & Heavy-Hitter Eviction

SnapKV: LLM Knows What You are Looking for Before Generation. Yuhong Li, Yingbing Huang, Bowen Yang, Bharat Venkitesh, Acyr Locatelli, Hanchen Ye, Tianle Cai, Patrick Lewis, Deming Chen. Arxiv 2024.

Model Tells You What to Discard: Adaptive KV Cache Compression for LLMs. Suyu Ge, Yunan Zhang, Liyuan Liu, Minjia Zhang, Jiawei Han, Jianfeng Gao. ICLR 2024 Oral.

Keyformer: KV Cache Reduction through Key Tokens Selection for Efficient Generative Inference. Muhammad Adnan, Akhil Arunkumar, Gaurav Jain, Prashant J. Nair, Ilya Soloveychik, Purushotham Kamath. Arxiv 2024.

A Simple and Effective L2 Norm-Based Strategy for KV Cache Compression. Alessio Devoto, Yu Zhao, Simone Scardapane, Pasquale Minervini. Arxiv 2024.

Attention Score is not All You Need for Token Importance Indicator in KV Cache Reduction: Value Also Matters. Zhiyu Guo, Hidetaka Kamigaito, Taro Watanabe. Arxiv 2024.

LazyLLM: Dynamic Token Pruning for Efficient Long Context LLM Inference. Qichen Fu, Minsik Cho, Thomas Merth, Sachin Mehta, Mohammad Rastegari, Mahyar Najibi. Arxiv 2024.

A2SF: Accumulative Attention Scoring with Forgetting Factor for Token Pruning in Transformer Decoder. Hyun-rae Jo, Dongkun Shin. Arxiv 2024.

NACL: A General and Effective KV Cache Eviction Framework for LLMs at Inference Time. Yilong Chen, Guoxia Wang, Junyuan Shang, Shiyao Cui, Zhenyu Zhang, Tingwen Liu, Shuohuan Wang, Yu Sun, Dianhai Yu, Hua Wu. ACL 2024.

BUZZ: Beehive-structured Sparse KV Cache with Segmented Heavy Hitters for Efficient LLM Inference. Junqi Zhao, Zhijin Fang, Shu Li, Shaohui Yang, Shichao He. Arxiv 2024.

TokenSelect: Efficient Long-Context Inference and Length Extrapolation for LLMs via Dynamic Token-Level KV Cache Selection. Wei Wu, Zhuoshi Pan, Chao Wang, Liyi Chen, Yunchu Bai, Kun Fu, Zheng Wang, Hui Xiong. Arxiv 2024.

Recycled Attention: Efficient inference for long-context language models. Fangyuan Xu, Tanya Goyal, Eunsol Choi. Arxiv 2024.

Squeezed Attention: Accelerating Long Context Length LLM Inference. Coleman Hooper, Sehoon Kim, Hiva Mohammadzadeh, Monishwaran Maheswaran, June Paik, Michael W. Mahoney, Kurt Keutzer, Amir Gholami. Arxiv 2024.

SparseAccelerate: Efficient Long-Context Inference for Mid-Range GPUs. James Vo. Arxiv 2024.

SCOPE: Optimizing Key-Value Cache Compression in Long-context Generation. Jialong Wu, Zhenglin Wang, Linhai Zhang, Yilong Lai, Yulan He, Deyu Zhou. Arxiv 2024.

FastKV: KV Cache Compression for Fast Long-Context Processing with Token-Selective Propagation. Dongwon Jo, Jiwon Song, Yulhwa Kim, Jae-Joon Kim. Arxiv 2025.

Identify Critical KV Cache in LLM Inference from an Output Perturbation Perspective. Yuan Feng, Junlin Lv, Yukun Cao, Xike Xie, S Kevin Zhou. Arxiv 2025.

Exploiting Sparsity for Long Context Inference: Million Token Contexts on Commodity GPUs. Ryan Synk, Monte Hoover, John Kirchenbauer, Neel Jain, Alex Stein, Manli Shu, Josue Melendez Sanchez, Ramani Duraiswami, Tom Goldstein. Arxiv 2025.

Q-Filters: Leveraging QK Geometry for Efficient KV Cache Compression. Nathan Godey, Alessio Devoto, Yu Zhao, Simone Scardapane, Pasquale Minervini, Éric de la Clergerie, Benoît Sagot. Arxiv 2025.

LLMs Know What to Drop: Self-Attention Guided KV Cache Eviction for Efficient Long-Context Inference. Guangtao Wang, Shubhangi Upasani, Chen Wu, Darshan Gandhi, Jonathan Li, Changran Hu, Bo Li, Urmish Thakker. ICLR 2025.

LagKV: Lag-Relative Information of the KV Cache Tells Which Tokens Are Important. Manlai Liang, JiaMing Zhang, Xiong Li, Jinlong Li. Arxiv 2025.

KeepKV: Eliminating Output Perturbation in KV Cache Compression for Efficient LLMs Inference. Yuxuan Tian, Zihan Wang, Yebo Peng, Aomufei Yuan, Zhiming Wang, Bairen Yi, Xin Liu, Yong Cui, Tong Yang. Arxiv 2025.

CAOTE: KV Caching through Attention Output Error based Token Eviction. Raghavv Goel, Junyoung Park, Mukul Gagrani, Dalton Jones, Matthew Morse, Harper Langston, Mingu Lee, Chris Lott. Arxiv 2025.

Mustafar: Promoting Unstructured Sparsity for KV Cache Pruning in LLM Inference. Donghyeon Joo, Helya Hosseini, Ramyad Hadidi, Bahar Asgari. Arxiv 2025.

AhaKV: Adaptive Holistic Attention-Driven KV Cache Eviction for Efficient Inference of Large Language Models. Yifeng Gu, Zicong Jiang, Jianxiu Jin, Kailing Guo, Ziyang Zhang, Xiangmin Xu. Arxiv 2025.

Multipole Attention for Efficient Long Context Reasoning. Coleman Hooper, Sebastian Zhao, Luca Manolache, Sehoon Kim, Michael W. Mahoney, Yakun Sophia Shao, Kurt Keutzer, Amir Gholami. Arxiv 2025.

LazyEviction: Lagged KV Eviction with Attention Pattern Observation for Efficient Long Reasoning. Haoyue Zhang, Hualei Zhang, Xiaosong Ma, Jie Zhang, Song Guo. Arxiv 2025.

Think Clearly: Improving Reasoning via Redundant Token Pruning. Daewon Choi, Jimin Lee, Jihoon Tack, Woomin Song, Saket Dingliwal, Sai Muralidhar Jayanthi, Bhavana Ganesh, Jinwoo Shin, Aram Galstyan, Sravan Babu Bodapati. Arxiv 2025.

SlimInfer: Accelerating Long-Context LLM Inference via Dynamic Token Pruning. Lingkun Long, Rubing Yang, Yushi Huang, Desheng Hui, Ao Zhou, Jianlei Yang. Arxiv 2025.

Retrospective Sparse Attention for Efficient Long-Context Generation. Seonghwan Choi, Beomseok Kang, Dongwon Jo, Jae-Joon Kim. Arxiv 2025.

Value-Aware Stochastic KV Cache Eviction for Reasoning Models. Ting-Yun Chang, Harvey Yiyun Fu, Deqing Fu, Chenghao Yang, Jesse Thomason, Robin Jia. Arxiv 2026.

IntentKV: Cross-Turn Intent-Aware KV Cache Pruning for Agent Inference. Junjie Li, Jiong Lou, Jie Li. Arxiv 2026.

FlashMemory-DeepSeek-V4: Lightning Index Ultra-Long Context via Lookahead Sparse Attention. Yan Wang, Qifan Zhang, Jiachen Yu, Tian Liang, Dongyang Ma, Xiang Hu, Zibo Lin, Chunyang Li, Zhichao Wang, Miao Peng, Nuo Chen, Jia Li, Yujiu Yang, Haitao Mi, Dong Yu. Arxiv 2026.

MemDecay: Region-Aware KV Cache Eviction for Efficient LLM Agent Inference. Venkatesha Matam, Keon Kim. Arxiv 2026.

KVpop -- Key-Value Cache Compression with Predictive Online Pruning. Lukas Hauzenberger, Niklas Schmidinger, Anamaria-Roberta Hartl, David Stap, Thomas Schmied, Sebastian Böck, Günter Klambauer, Sepp Hochreiter. Arxiv 2026.

CONF-KV: Confidence-Aware KV Cache Eviction with Mixed-Precision Storage for Long-Horizon LLM. Yubo Li, Yidi Miao. Arxiv 2026.

3.1.2 Streaming & Sliding-Window Retention

Training-Free Exponential Extension of Sliding Window Context with Cascading KV Cache. Jeffrey Willette, Heejun Lee, Youngwan Lee, Myeongjae Jeon, Sung Ju Hwang. Arxiv 2024.

Farewell to Length Extrapolation, a Training-Free Infinite Context with Finite Attention Scope. Xiaoran Liu, Qipeng Guo, Yuerong Song, Zhigeng Liu, Kai Lv, Hang Yan, Linlin Li, Qun Liu, Xipeng Qiu. Arxiv 2024.

Ltri-LLM: Streaming Long Context Inference for LLMs with Training-Free Dynamic Triangular Attention Pattern. Hongyin Tang, Di Xiu, Lanrui Wang, Xiurui Geng, Jingang Wang, Xunliang Cai. Arxiv 2024.

SepLLM: Accelerate Large Language Models by Compressing One Segment into One Separator. Guoxuan Chen, Han Shi, Jiawei Li, Yihang Gao, Xiaozhe Ren, Yimeng Chen, Xin Jiang, Zhenguo Li, Weiyang Liu, Chao Huang. Arxiv 2024.

Round Attention: A Novel Round-Level Attention Mechanism to Accelerate LLM Inference. Yaohua Tang, Zhicheng Hu, Kun Cheng, Fan Mo, Qiheng Lv, Hua Wang, Zhi Chen. Arxiv 2025.

Dialogue Without Limits: Constant-Sized KV Caches for Extended Responses in LLMs. Ravi Ghadia, Avinash Kumar, Gaurav Jain, Prashant Nair, Poulami Das. Arxiv 2025.

WindowKV: Task-Adaptive Group-Wise KV Cache Window Selection for Efficient LLM Inference. Youhui Zuo, Sibo Wei, Chen Zhang, Zhuorui Liu, Wenpeng Lu, Dawei Song. Arxiv 2025.

3.1.3 Query-Aware & Learnable Retention

Quest: Query-Aware Sparsity for Efficient Long-Context LLM Inference. Jiaming Tang, Yilong Zhao, Kan Zhu, Guangxuan Xiao, Baris Kasikci, Song Han. ICML 2024.

CItruS: Chunked Instruction-aware State Eviction for Long Sequence Modeling. Yu Bai, Xiyuan Zou, Heyan Huang, Sanxing Chen, Marc-Antoine Rondeau, Yang Gao, Jackie Chi Kit Cheung. Arxiv 2024.

QuickLLaMA: Query-aware Inference Acceleration for Large Language Models. Jingyao Li, Han Shi, Xin Jiang, Zhenguo Li, Hong Xu, Jiaya Jia. Arxiv 2024.

RazorAttention: Efficient KV Cache Compression Through Retrieval Heads. Hanlin Tang, Yang Lin, Jing Lin, Qingsen Han, Shikuan Hong, Yiwu Yao, Gongyi Wang. Arxiv 2024.

ThinK: Thinner Key Cache by Query-Driven Pruning. Yuhui Xu, Zhanming Jie, Hanze Dong, Lei Wang, Xudong Lu, Aojun Zhou, Amrita Saha, Caiming Xiong, Doyen Sahoo. ICLR 2025.

CSKV: Training-Efficient Channel Shrinking for KV Cache in Long-Context Scenarios. Luning Wang, Shiyao Li, Xuefei Ning, Zhihang Yuan, Shengen Yan, Guohao Dai, Yu Wang. Arxiv 2024.

Locret: Enhancing Eviction in Long-Context LLM Inference with Trained Retaining Heads. Yuxiang Huang, Binhang Yuan, Xu Han, Chaojun Xiao, Zhiyuan Liu. Arxiv 2024.

DuoAttention: Efficient Long-Context LLM Inference with Retrieval and Streaming Heads. Guangxuan Xiao, Jiaming Tang, Jingwei Zuo, Junxian Guo, Shang Yang, Haotian Tang, Yao Fu, Song Han. Arxiv 2024.

In-context KV-Cache Eviction for LLMs via Attention-Gate. Zihao Zeng, Bokai Lin, Tianqi Hou, Hao Zhang, Zhijie Deng. Arxiv 2024.

Boosting Long-Context Information Seeking via Query-Guided Activation Refilling. Hongjin Qian, Zheng Liu, Peitian Zhang, Zhicheng Dou, Defu Lian. Arxiv 2024.

AttentionPredictor: Temporal Pattern Matters for Efficient LLM Inference. Qingyue Yang, Jie Wang, Xing Li, Zhihai Wang, Chen Chen, Lei Chen, Xianzhi Yu, Wulong Liu, Jianye Hao, Mingxuan Yuan, Bin Li. Arxiv 2025.

Activation-aware Probe-Query: Effective Key-Value Retrieval for Long-Context LLMs Inference. Qingfa Xiao, Jiachuan Wang, Haoyang Li, Cheng Deng, Jiaqi Tang, Shuangyin Li, Yongqi Zhang, Jun Wang, Lei Chen. Arxiv 2025.

Unshackling Context Length: An Efficient Selective Attention Approach through Query-Key Compression. Haoyu Wang, Tong Teng, Tianyu Guo, An Xiao, Duyu Tang, Hanting Chen, Yunhe Wang. Arxiv 2025.

TokenButler: Token Importance is Predictable. Yash Akhauri, Ahmed F AbouElhamayed, Yifei Gao, Chi-Chih Chang, Nilesh Jain, Mohamed S. Abdelfattah. Arxiv 2025.

KV-Distill: Nearly Lossless Learnable Context Compression for LLMs. Vivek Chari, Guanghui Qin, Benjamin Van Durme. Arxiv 2025.

PromptDistill: Query-based Selective Token Retention in Intermediate Layers for Efficient Large Language Model Inference. Weisheng Jin, Maojia Song, Tej Deep Pala, Yew Ken Chia, Amir Zadeh, Chuan Li, Soujanya Poria. Arxiv 2025.

Cache Me If You Can: How Many KVs Do You Need for Effective Long-Context LMs?. Adithya Bhaskar, Alexander Wettig, Tianyu Gao, Yihe Dong, Danqi Chen. Arxiv 2025.

SparK: Query-Aware Unstructured Sparsity with Recoverable KV Cache Channel Pruning. Huanxuan Liao, Yixing Xu, Shizhu He, Guanchen Li, Xuanwu Yin, Dong Li, Emad Barsoum, Jun Zhao, Kang Liu. Arxiv 2025.

LKV: End-to-End Learning of Head-wise Budgets and Token Selection for LLM KV Cache Eviction. Enshuai Zhou, Yifan Hao, Chao Wang, Rui Zhang, Di Huang, Jiaming Guo, Xing Hu, Zidong Du, Qi Guo, Yunji Chen. Arxiv 2026.

Neurocache: Efficient Vector Retrieval for Long-range Language Modeling. Ali Safaya, Deniz Yuret. Arxiv 2024.

IndexMem: Learned KV-Cache Eviction with Latent Memory for Long-Context LLM Inference. Xintong Yang, Hao Gu, Binxing Xu, Lujun Li, Bei Liu, Jiacheng Liu, Qiyuan Zhu, Sirui Han, Yike Guo. Arxiv 2026.

3.1.4 Layer-Budget / Merge / Hybrid Eviction

GRKV: Global Regression for Training-Free KV Cache Compression in Long-Context LLMs. Junjie Peng, You Wu, Haoyi Wu, Jialong Han, Xiaohua Xie, Kewei Tu, Jianhuang Lai. Arxiv 2026.

WaveFilter: Enhancing the Long-Context Capability of Diffusion LLMs via Wavelet-Guided KV Cache Filtering. Jinnan Yang, Yan Wang, Zhen Bi, Kehao Wu, Xiaojie Li, Jungang Lou, Zechao Li, Jing Liu. Arxiv 2026.

ChunkAttention: Efficient Self-Attention with Prefix-Aware KV Cache and Two-Phase Partition. Lu Ye, Ze Tao, Yong Huang, Yang Li. Arxiv 2024.

Efficient LLM Inference with Kcache. Qiaozhi He, Zhihua Wu. Arxiv 2024.

PyramidInfer: Pyramid KV Cache Compression for High-throughput LLM Inference. William Brandon, Mayank Mishra, Aniruddha Nrusimha, Rameswar Panda, Jonathan Ragan Kelly. Arxiv 2024.

PyramidKV: Dynamic KV Cache Compression based on Pyramidal Information Funneling. Zefan Cai., Yichi Zhang, Bofei Gao, Tianyu Liu, Keming Lu, Wayne Xiong, Yue Dong, Baobao Chang, Junjie Hu, Wen Xiao. Arxiv 2024.

Effectively Compress KV Heads for LLM. Hao Yu, Zelan Yang, Shen Li, Yong Li, Jianxin Wu. Arxiv 2024.

D2O: Dynamic Discriminative Operations for Efficient Generative Inference of Large Language Models. Zhongwei Wan, Xinjian Wu, Yu Zhang, Yi Xin, Chaofan Tao, Zhihong Zhu, Xin Wang, Siqi Luo, Jing Xiong, Mi Zhang. Arxiv 2024.

Model Tells You Where to Merge: Adaptive KV Cache Merging for LLMs on Long-Context Tasks. Zheng Wang, Boxiao Jin, Zhongzhi Yu, Minjia Zhang. Arxiv 2024.

Optimizing KV Cache Eviction in LLMs: Adaptive Allocation for Enhanced Budget Utilization. Yuan Feng, Junlin Lv, Yukun Cao, Xike Xie, S. Kevin Zhou. Arxiv 2024.

RetrievalAttention: Accelerating Long-Context LLM Inference via Vector Retrieval. Di Liu, Meng Chen, Baotong Lu, Huiqiang Jiang, Zhenhua Han, Qianxi Zhang, Qi Chen, Chengruidong Zhang, Bailu Ding, Kai Zhang, Chen Chen, Fan Yang, Yuqing Yang, Lili Qiu. Arxiv 2024.

Discovering the Gems in Early Layers: Accelerating Long-Context LLMs with 1000x Input Token Reduction. Zhenmei Shi, Yifei Ming, Xuan-Phi Nguyen, Yingyu Liang, Shafiq Joty. Arxiv 2024.

Inference-Friendly Models With MixAttention. Shashank Rajput, Ying Sheng, Sean Owen, Vitaliy Chiley. Arxiv 2024.

KV-Compress: Paged KV-Cache Compression with Variable Compression Rates per Attention Head. Isaac Rehg. Arxiv 2024.

SimLayerKV: A Simple Framework for Layer-Level KV Cache Reduction. Xuan Zhang, Cunxiao Du, Chao Du, Tianyu Pang, Wei Gao, Min Lin. Arxiv 2024.

MagicPIG: LSH Sampling for Efficient LLM Generation. Zhuoming Chen, Ranajoy Sadhukhan, Zihao Ye, Yang Zhou, Jianyu Zhang, Niklas Nolte, Yuandong Tian, Matthijs Douze, Leon Bottou, Zhihao Jia, Beidi Chen. Arxiv 2024.

Not All Heads Matter: A Head-Level KV Cache Compression Method with Integrated Retrieval and Reasoning. Yu Fu, Zefan Cai, Abedelkadir Asi, Wayne Xiong, Yue Dong, Wen Xiao. Arxiv 2024.

Long Sequence Modeling with Attention Tensorization: From Sequence to Tensor Learning. Aosong Feng, Rex Ying, Leandros Tassiulas. Arxiv 2024.

Compressing KV Cache for Long-Context LLM Inference with Inter-Layer Attention Similarity. Da Ma, Lu Chen, Situo Zhang, Yuxun Miao, Su Zhu, Zhi Chen, Hongshen Xu, Hanqi Li, Shuai Fan, Lei Pan, Kai Yu. Arxiv 2024.

ClusterKV: Manipulating LLM KV Cache in Semantic Space for Recallable Compression. Guangda Liu, Chengwei Li, Jieru Zhao, Chenqi Zhang, Minyi Guo. Arxiv 2024.

XKV: Personalized KV Cache Memory Reduction for Long-Context LLM Inference. Weizhuo Li, Zhigang Wang, Yu Gu, Ge Yu. Arxiv 2024.

EMS: Adaptive Evict-then-Merge Strategy for Head-wise KV Cache Compression Based on Global-Local Importance. Yingxin Li, Ye Li, Yuan Meng, Xinzhu Ma, Zihan Geng, Shutao Xia, Zhi Wang. Arxiv 2024.

ZigZagkv: Dynamic KV Cache Compression for Long-context Modeling based on Layer Uncertainty. Meizhi Zhong, Xikai Liu, Chen Zhang, Yikun Lei, Yan Gao, Yao Hu, Kehai Chen, Min Zhang. Arxiv 2024.

More Tokens, Lower Precision: Towards the Optimal Token-Precision Trade-off in KV Cache Compression. Jiebin Zhang, Dawei Zhu, Yifan Song, Wenhao Wu, Chuqiao Kuang, Xiaoguang Li, Lifeng Shang, Qun Liu, Sujian Li. Arxiv 2024.

DynamicKV: Task-Aware Adaptive KV Cache Compression for Long Context LLMs. Xiabin Zhou, Wenbin Wang, Minyan Zeng, Jiaxian Guo, Xuebo Liu, Li Shen, Min Zhang, Liang Ding. Arxiv 2024.

HashEvict: A Pre-Attention KV Cache Eviction Strategy using Locality-Sensitive Hashing. Minghui Liu, Tahseen Rabbani, Tony O'Halloran, Ananth Sankaralingam, Mary-Anne Hartley, Brian Gravelle, Furong Huang, Cornelia Fermüller, Yiannis Aloimonos. Arxiv 2024.

TreeKV: Smooth Key-Value Cache Compression with Tree Structures. Ziwei He, Jian Yuan, Haoli Bai, Jingwen Leng, Bo Jiang. Arxiv 2025.

Sigma: Differential Rescaling of Query, Key and Value for Efficient Language Models. Zhenghao Lin, Zihao Tang, Xiao Liu, Yeyun Gong, Yi Cheng, Qi Chen, Hang Li, Ying Xin, Ziyue Yang, Kailai Yang, Yu Yan, Xiao Liang, Shuai Lu, Yiming Huang, Zheheng Luo, Lei Qu, Xuan Feng, Yaoxiang Wang, Yuqing Xia, Feiyang Chen, Yuting Jiang, Yasen Hu, Hao Ni, Binyang Li, Guoshuai Zhao, Jui-Hao Chiang, Zhongxin Guo, Chen Lin, Kun Kuang, Wenjie Li, Yelong Shen, Jian Jiao, Peng Cheng, Mao Yang. Arxiv 2025.

CAKE: Cascading and Adaptive KV Cache Eviction with Layer Preferences. Ziran Qin, Yuchen Cao, Mingbao Lin, Wen Hu, Shixuan Fan, Ke Cheng, Weiyao Lin, Jianguo Li. ICLR 2025.

Can LLMs Maintain Fundamental Abilities under KV Cache Compression?. Xiang Liu, Zhenheng Tang, Hong Chen, Peijie Dong, Zeyu Li, Xiuze Zhou, Bo Li, Xuming Hu, Xiaowen Chu. Arxiv 2025.

Tactic: Adaptive Sparse Attention with Clustering and Distribution Fitting for Long-Context LLMs. Kan Zhu, Tian Tang, Qinyu Xu, Yile Gu, Zhichen Zeng, Rohan Kadekodi, Liangyu Zhao, Ang Li, Arvind Krishnamurthy, Baris Kasikci. Arxiv 2025.

BaKlaVa -- Budgeted Allocation of KV cache for Long-context Inference. Ahmed Burak Gulhan, Krishna Teja Chitty-Venkata, Murali Emani, Mahmut Kandemir, Venkatram Vishwanath. Arxiv 2025.

RocketKV: Accelerating Long-Context LLM Inference via Two-Stage KV Cache Compression. Payman Behnam, Yaosheng Fu, Ritchie Zhao, Po-An Tsai, Zhiding Yu, Alexey Tumanov. Arxiv 2025.

DBudgetKV: Dynamic Budget in KV Cache Compression for Ensuring Optimal Performance. Xuanfan Ni, Liyan Xu, Chenyang Lyu, Longyue Wang, Mo Yu, Lemao Liu, Fandong Meng, Jie Zhou, Piji Li. Arxiv 2025.

FairKV: Balancing Per-Head KV Cache for Fast Multi-GPU Inference. Bingzhe Zhao, Ke Cheng, Aomufei Yuan, Yuxuan Tian, Ruiguang Zhong, Chengchen Hu, Tong Yang, Lian Yu. Arxiv 2025.

CoKV: Optimizing KV Cache Allocation via Cooperative Game. Qiheng Sun, Hongwei Zhang, Haocheng Xia, Jiayao Zhang, Jinfei Liu, Kui Ren. Arxiv 2025.

MEDA: Dynamic KV Cache Allocation for Efficient Multimodal Long-Context Inference. Zhongwei Wan, Hui Shen, Xin Wang, Che Liu, Zheda Mai, Mi Zhang. NAACL 2025.

WeightedKV: Attention Scores Weighted Key-Value Cache Merging for Large Language Models. Jian Yuan, Ziwei He, Haoli Bai, Jingwen Leng, Bo Jiang. ICASSP 2025.

KVCrush: Key value cache size-reduction using similarity in head-behaviour. Gopi Krishna Jha, Sameh Gobriel, Liubov Talamanova, Alexander Kozlov, Nilesh Jain. Arxiv 2025.

ZeroMerge: Parameter-Free KV Cache Compression for Memory-Efficient Long-Context LLMs. Xin Liu, Pei Liu, Guoming Tang. Arxiv 2025.

SentenceKV: Efficient LLM Inference via Sentence-Level Semantic KV Caching. Yuxuan Zhu, Ali Falahati, David H. Yang, Mohammad Mohammadi Amiri. Arxiv 2025.

dKV-Cache: The Cache for Diffusion Language Models. Xinyin Ma, Runpeng Yu, Gongfan Fang, Xinchao Wang. Arxiv 2025.

TailorKV: A Hybrid Framework for Long-Context Inference via Tailored KV Cache Optimization. Dingyu Yao, Bowen Shen, Zheng Lin, Wei Liu, Jian Luan, Bin Wang, Weiping Wang. Arxiv 2025.

R-KV: Redundancy-aware KV Cache Compression for Training-Free Reasoning Models Acceleration. Zefan Cai, Wen Xiao, Hanshi Sun, Cheng Luo, Yikai Zhang, Ke Wan, Yucheng Li, Yeyang Zhou, Li-Wen Chang, Jiuxiang Gu, Zhen Dong, Anima Anandkumar, Abedelkadir Asi, Junjie Hu. Arxiv 2025.

KVzip: Query-Agnostic KV Cache Compression with Context Reconstruction. Jang-Hyun Kim, Jinuk Kim, Sangwoo Kwon, Jae W. Lee, Sangdoo Yun, Hyun Oh Song. Arxiv 2025.

Accelerating Diffusion Language Model Inference via Efficient KV Caching and Guided Diffusion. Zhanqiu Hu, Jian Meng, Yash Akhauri, Mohamed S. Abdelfattah, Jae-sun Seo, Zhiru Zhang, Udit Gupta. Arxiv 2025.

Inference-Time Hyper-Scaling with KV Cache Compression. Adrian Łańcucki, Konrad Staniszewski, Piotr Nawrot, Edoardo M. Ponti. Arxiv 2025.

Paged Attention Meets FlexAttention: Unlocking Long-Context Efficiency in Deployed Inference. Thomas Joshi, Herman Saini, Neil Dhillon, Antoni Viros i Martin, Kaoutar El Maghraoui. Arxiv 2025.

Efficient Long-Context LLM Inference via KV Cache Clustering. Jie Hu, Shengnan Wang, Yutong He, Ping Gong, Jiawei Yi, Juncheng Zhang, Youhui Bai, Renhai Chen, Gong Zhang, Cheng Li, Kun Yuan. Arxiv 2025.

AlayaDB: The Data Foundation for Efficient and Effective Long-context LLM Inference Yangshen Deng, Zhengxin You, Long Xiang, Qilong Li, Peiqi Yuan, Zhaoyang Hong, Yitao Zheng, Wanting Li, Runzhong Li, Haotian Liu, Kyriakos Mouratidis, Man Lung Yiu, Huan Li, Qiaomu Shen, Rui Mao, Bo Tang. SIGMOD 2025.

Spotlight Attention: Towards Efficient LLM Generation via Non-linear Hashing-based KV Cache Retrieval. Wenhao Li, Yuxin Zhang, Gen Luo, Haiyuan Wan, Ziyang Gong, Fei Chao, Rongrong Ji. Arxiv 2025.

GraphKV: Breaking the Static Selection Paradigm with Graph-Based KV Cache Eviction. Xuelin Li, Xiangqi Jin, Linfeng Zhang. Arxiv 2025.

KVCompose: Efficient Structured KV Cache Compression with Composite Tokens. Dmitry Akulov, Mohamed Sana, Antonio De Domenico, Tareq Si Salem, Nicola Piovesan, Fadhel Ayed. Arxiv 2025.

EvolKV: Evolutionary KV Cache Compression for LLM Inference. Bohan Yu, Yekun Chai. Arxiv 2025.

LAVa: Layer-wise KV Cache Eviction with Dynamic Budget Allocation. Yiqun Shen, Song Yuan, Zhengze Zhang, Xiaoliang Wang, Daxin Jiang, Nguyen Cam-Tu. Arxiv 2025.

UniGist: Towards General and Hardware-aligned Sequence-level Long Context Compression. Chenlong Deng, Zhisong Zhang, Kelong Mao, Shuaiyi Li, Tianqing Fang, Hongming Zhang, Haitao Mi, Dong Yu, Zhicheng Dou. Arxiv 2025.

EpiCache: Episodic KV Cache Management for Long Conversational Question Answering. Minsoo Kim, Arnav Kundu, Hana_Byul Kim, Richa Dixit, Minsik Cho. Arxiv 2025.

ProxyAttn: Guided Sparse Attention via Representative Heads. Yixuan Wang, Huang He, Siqi Bao, Hua Wu, Haifeng Wang, Qingfu Zhu, Wanxiang Che. Arxiv 2025.

VLA-Pruner: Temporal-Aware Dual-Level Visual Token Pruning for Efficient Vision-Language-Action Inference. Ziyan Liu, Yeqiu Chen, Hongyi Cai, Tao Lin, Shuo Yang, Zheng Liu, Bo Zhao. Arxiv 2025.

Revisiting Multimodal KV Cache Compression: A Frequency-Domain-Guided Outlier-KV-Aware Approach. Yaoxin Yang, Peng Ye, Xudong Tan, Chongjun Tu, Maosen Zhao, Jia Hao, Tao Chen. Arxiv 2025.

EchoKV: Efficient KV Cache Compression via Similarity-Based Reconstruction. Yixuan Wang, Shiyu Ji, Yijun Liu, Qingfu Zhu, Wanxiang Che. Arxiv 2026.

TriAttention: Efficient Long Reasoning with Trigonometric KV Compression. Weian Mao, Xi Lin, Wei Huang, Yuxin Xie, Tianfu Fu, Bohan Zhuang, Song Han, Yukang Chen. Arxiv 2026.

Comparative Characterization of KV Cache Management Strategies for LLM Inference. Oteo Mamo. Arxiv 2026.

IceCache: Memory-efficient KV-cache Management for Long-Sequence LLMs. Yuzhen Mao, Qitong Wang, Martin Ester, Ke Li. Arxiv 2026.

Reformulating KV Cache Eviction Problem for Long-Context LLM Inference. Tho Mai, Joo-Young Kim. Arxiv 2026.

Make Each Token Count: Towards Improving Long-Context Performance with KV Cache Eviction. Ngoc Bui, Hieu Trung Nguyen, Arman Cohan, Rex Ying. Arxiv 2026.

Minimal-Intervention KV Retention: A Design-Space Study and a Diversity-Penalty Survivor. Libo Sun, Po-wei Harn, Peixiong He, Xiao Qin. Arxiv 2026.

3.2 Quantization / Compression

MiniCache: KV Cache Compression in Depth Dimension for Large Language Models. Akide Liu, Jing Liu, Zizheng Pan, Yefei He, Gholamreza Haffari, Bohan Zhuang. NeurIPS 2024.

UNComp: Uncertainty-Aware Long-Context Compressor for Efficient Large Language Model Inference. Jing Xiong, Jianghan Shen, Fanghua Ye, Chaofan Tao, Zhongwei Wan, Jianqiao Lu, Xun Wu, Chuanyang Zheng, Zhijiang Guo, Lingpeng Kong, Ngai Wong. Arxiv 2024.

LoRC: Low-Rank Compression for LLMs KV Cache with a Progressive Compression Strategy. Rongzhi Zhang, Kuang Wang, Liyuan Liu, Shuohang Wang, Hao Cheng, Chao Zhang, Yelong Shen. Arxiv 2024.

Lossless KV Cache Compression to 2%. Zhen Yang, J.N.Han, Kan Wu, Ruobing Xie, An Wang, Xingwu Sun, Zhanhui Kang. Arxiv 2024.

MatryoshkaKV: Adaptive KV Compression via Trainable Orthogonal Projection. Bokai Lin, Zihao Zeng, Zipeng Xiao, Siqi Kou, Tianqi Hou, Xiaofeng Gao, Hao Zhang, Zhijie Deng. Arxiv 2024.

When Precision Meets Position: BFloat16 Breaks Down RoPE in Long-Context Training. Haonan Wang, Qian Liu, Chao Du, Tongyao Zhu, Cunxiao Du, Kenji Kawaguchi, Tianyu Pang. Arxiv 2024.

Pushing the Limits of LLM Inference via 2-Bit Layer-Discriminative KV Cache. Akshat Sharma, Hangliang Ding, Jianping Li, Neel Dani, Minjia Zhang. Arxiv 2024.

BalanceKV: KV Cache Compression through Discrepancy Theory. Insu Han, Michael Kapralov, Ekaterina Kochetkova, Kshiteej Sheth, Amir Zandieh. Arxiv 2025.

RoSTE: An Efficient Quantization-Aware Supervised Fine-Tuning Approach for Large Language Models. Quan Wei, Chung-Yiu Yau, Hoi-To Wai, Yang (Katie)Zhao, Dongyeop Kang, Youngsuk Park, Mingyi Hong. Arxiv 2025.

SVDq: 1.25-bit and 410x Key Cache Compression for LLM Attention. Hong Yankun, Li Xing, Zhen Hui-Ling, Yu Xianzhi, Liu Wulong, Yuan Mingxuan. Arxiv 2025.

EliteKV: Scalable KV Cache Compression via RoPE Frequency Selection and Joint Low-Rank Projection. Yuhao Zhou, Sirui Song, Boyang Liu, Zhiheng Xi, Senjie Jin, Xiaoran Fan, Zhihao Zhang, Wei Li, Xuanjing Huang. Arxiv 2025.

FreqKV: Frequency Domain Key-Value Compression for Efficient Context Window Extension. Jushi Kai, Boyi Zeng, Yixuan Wang, Haoli Bai, Bo Jiang, Zhouhan Lin. Arxiv 2025.

ReCalKV: Low-Rank KV Cache Compression via Head Reordering and Offline Calibration. Xianglong Yan, Zhiteng Li, Tianao Zhang, Linghe Kong, Yulun Zhang, Xiaokang Yang. Arxiv 2025.

Beyond Homogeneous Attention: Memory-Efficient LLMs via Fourier-Approximated KV Cache. Xiaoran Liu, Siyang He, Qiqi Wang, Ruixiao Li, Yuerong Song, Zhigeng Liu, Linlin Li, Qun Liu, Zengfeng Huang, Qipeng Guo, Ziwei He, Xipeng Qiu. Arxiv 2025.

SpindleKV: A Novel KV Cache Reduction Method Balancing Both Shallow and Deep Layers. Zicong Tang, Shi Luohe, Zuchao Li, Baoyuan Qi, Guoming Liu, Lefei Zhang, Ping Wang. ACL 2025.

Compactor: Calibrated Query-Agnostic KV Cache Compression with Approximate Leverage Scores. Vivek Chari, Benjamin Van Durme. Arxiv 2025.

HCAttention: Extreme KV Cache Compression via Heterogeneous Attention Computing for LLMs. Dongquan Yang, Yifan Yang, Xiaotian Yu, Xianbiao Qi, Rong Xiao. Arxiv 2025.

FAEDKV: Infinite-Window Fourier Transform for Unbiased KV Cache Compression. Runchao Li, Yao Fu, Mu Sheng, Xianxuan Long, Haotian Yu, Pan Li. Arxiv 2025.

CompressKV: Semantic Retrieval Heads Know What Tokens are Not Important Before Generation. Xiaolin Lin, Jingcun Wang, Olga Kondrateva, Yiyu Shi, Bing Li, Grace Li Zhang. Arxiv 2025.

OjaKV: Context-Aware Online Low-Rank KV Cache Compression with Oja's Rule. Yuxuan Zhu, David H. Yang, Mohammad Mohammadi Amiri, Keerthiram Murugesan, Tejaswini Pedapati, Pin-Yu Chen. Arxiv 2025.

Limits of KV Cache Compression for Tensor Attention based Autoregressive Transformers. Yifang Chen, Xiaoyu Li, Yingyu Liang, Zhenmei Shi, Zhao Song, Yu Tian. Arxiv 2025.

CSR:Achieving 1 Bit Key-Value Cache via Sparse Representation. Hongxuan Zhang, Yao Zhao, Jiaqi Zheng, Chenyi Zhuang, Jinjie Gu, Guihai Chen. AAAI 2025.

Dynamic Memory Compression: Retrofitting LLMs for Accelerated Inference. Piotr Nawrot, Adrian Łańcucki, Marcin Chochowski, David Tarjan, Edoardo M. Ponti. Arxiv 2024.

OrthoRank: Token Selection via Sink Token Orthogonality for Efficient LLM inference. Seungjun Shin, Jaehoon Oh, Dokwan Oh. ICML 2025.

ARKV: Adaptive and Resource-Efficient KV Cache Management under Limited Memory Budget for Long-Context Inference in LLMs. Jianlong Lei, Shashikant Ilager. Arxiv 2026.

DASH-KV: Accelerating Long-Context LLM Inference via Asymmetric KV Cache Hashing. Jinyu Guo, Zhihan Zhang, Jiehui Xie, Md. Tamim Iqbal, Dongshen Han, Lik-Hang Lee, Sung-Ho Bae, Jie Zou, Yang Yang, Chaoning Zhang. Arxiv 2026.

Beyond RAG: Task-Aware KV Cache Compression for Comprehensive Knowledge Reasoning. Giulio Corallo, Orion Weller, Fabio Petroni, Paolo Papotti. Arxiv 2025.

Hurwitz Quaternion Multiplicative Quantization for KV Cache Compression. Kabir Swain, Sijie Han, Daniel Karl I. Weidele, Mauro Martino, David Cox, Antonio Torralba. Arxiv 2026.

RaBitQCache: Rotated Binary Quantization for KVCache in Long Context LLM Inference. Wenhao Li, Jinhao Dong, Hailin Zhang, Wenhang Shi, Wei Lu, Xiaoyong Du. ICML 2026.

MosaicKV: Serving Long-Context LLM with Dynamic Two-D KV Cache Compression. Sheng Qiang, Ruiwei Chen, Yinpeng Wu, Jinyu Gu, Zhichao Hua, Yubin Xia, Binyu Zang, Haibo Chen. Arxiv 2026.

Information-Aware KV Cache Compression for Long Reasoning. Jushi Kai, Zhuiri Xiao, Alexandra Birch, Zhouhan Lin. Arxiv 2026.

RoPE-Aware Bit Allocation for KV-Cache Quantization. Fengfeng Liang, Yuechen Zhang, Jiaya Jia. Arxiv 2026.

Tangram: Unlocking Non-Uniform KV Cache Compression for Efficient Multi-turn LLM Serving. Hyungmin Kim, Minsoo Kim, Hongseok Kim, Jungwook Choi. Arxiv 2026.

NestedKV: Nested Memory Routing for Long-Context KV Cache Compression. Hong Chen, Xiang Liu, Yubo Gao, Yuxuan Fan, Bo Wang, Yuanlin Chu, Yuanguo Lin, Xuming Hu. Arxiv 2026.

Meta-Soft: Leveraging Composable Meta-Tokens for Context-Preserving KV Cache Compression. Wei Luo, Yi Huang, Songchen Ma, Huanyu Qu, Jiang Cai, Mingkun Xu. Arxiv 2026.

MuKV: Multi-Grained KV Cache Compression for Long Streaming Video Question-Answering. Junbin Xiao, Jiajun Chen, Tianxiang Sun, Xun Yang, Angela Yao. Arxiv 2026.

OSCAR: Offline Spectral Covariance-Aware Rotation for 2-bit KV Cache Quantization. Zhongzhu Zhou, Donglin Zhuang, Jisen Li, Ziyan Chen, Shuaiwen Leon Song, Ben Athiwaratkun, Xiaoxia Wu. Arxiv 2026.

Moment-KV: Momentum-Based Decode-Time KV Cache Compression for Long Generation. Soumyadeep Jana, Sagar Nishad, Sanasam Ranbir Singh. Arxiv 2026.

SPHERICAL KV: Angle-Domain Attention and Rate-Distortion Retention for Efficient Long-Context Inference. Anay Chauhan, Gurucharan Marthi Krishna Kumar, Arion Das, Amit Dhanda, Vinija Jain, Aman Chadha, Amitava Das. Arxiv 2026.

DepthWeave-KV: Token-Adaptive Cross-Layer Residual Factorization for Long-Context KV Cache Compression. Anna Cordoba, Adam Puente Tercero, Nerea Angulo Hijo, Mar Linares Tercero, Julia Barrientos, Ainhoa Miranda, Jesus Olivera. Arxiv 2026.

FreqDepthKV: Frequency-Guided Depth Sharing for Robust KV Cache Compression in Long-Context LLM Inference. Anna Córdoba, Adam Puente Tercero, Nerea Angulo Hijo, Mar Linares Tercero, Julia Barrientos, Ainhoa Miranda, Jesús Olivera. Arxiv 2026.

HiKV: Hierarchical Importance-Aware KV Cache with Hardware Acceleration for LLM Decoding. Chao Fang, Jun Yin, Man Shi, Marian Verhelst. Arxiv 2026.

C$^2$KV: Compressed and Composable KV Cache Reuse for Efficient LLM Inference. Chuheng Du, Junyi Chen, Hanlin Tang, Kan Liu, Tao Lan, Lin Qu, Chaoyue Niu, Shengzhong Liu, Guihai Chen, Fan Wu. Arxiv 2026.

3.3 Offloading / Hierarchical Cache

InstInfer: In-Storage Attention Offloading for Cost-Effective Long-Context LLM Inference. Xiurui Pan, Endian Li, Qiao Li, Shengwen Liang, Yizhou Shan, Ke Zhou, Yingwei Luo, Xiaolin Wang, Jie Zhang. Arxiv 2024.

InfiniPot: Infinite Context Processing on Memory-Constrained LLMs. Minsoo Kim, Kyuhong Shim, Jungwook Choi, Simyung Chang. Arxiv 2024.

ShadowKV: KV Cache in Shadows for High-Throughput Long-Context LLM Inference. Hanshi Sun, Li-Wen Chang, Wenlei Bao, Size Zheng, Ningxin Zheng, Xin Liu, Harry Dong, Yuejie Chi, Beidi Chen. Arxiv 2024.

Twilight: Adaptive Attention Sparsity with Hierarchical Top-p Pruning. Chaofan Lin, Jiaming Tang, Shuo Yang, Hanshuo Wang, Tian Tang, Boyu Tian, Ion Stoica, Song Han, Mingyu Gao. Arxiv 2025.

InfiniteHiP: Extending Language Model Context Up to 3 Million Tokens on a Single GPU. Heejun Lee, Geon Park, Jaduk Suh, Sung Ju Hwang. Arxiv 2025.

HeadInfer: Memory-Efficient LLM Inference by Head-wise Offloading. Cheng Luo, Zefan Cai, Hanshi Sun, Jinqi Xiao, Bo Yuan, Wen Xiao, Junjie Hu, Jiawei Zhao, Beidi Chen, Anima Anandkumar. Arxiv 2025.

MOM: Memory-Efficient Offloaded Mini-Sequence Inference for Long Context Language Models. Junyang Zhang, Tianyi Zhu, Cheng Luo, Anima Anandkumar. Arxiv 2025.

SlimPipe: Memory-Thrifty and Efficient Pipeline Parallelism for Long-Context LLM Training. Zhouyang Li, Yuliang Liu, Wei Zhang, Tailing Yuan, Bin Chen, Chengru Song, Di Zhang. Arxiv 2025.

Homogeneous Keys, Heterogeneous Values: Exploiting Local KV Cache Asymmetry for Long-Context LLMs. Wanyun Cui, Mingwei Xu. Arxiv 2025.

LaCache: Ladder-Shaped KV Caching for Efficient Long-Context Modeling of Large Language Models. Dachuan Shi, Yonggan Fu, Xiangchi Yuan, Zhongzhi Yu, Haoran You, Sixu Li, Xin Dong, Jan Kautz, Pavlo Molchanov, Yingyan (Celine)Lin. ICML 2025.

XQuant: Breaking the Memory Wall for LLM Inference with KV Cache Rematerialization. Aditya Tomar, Coleman Hooper, Minjae Lee, Haocheng Xi, Rishabh Tiwari, Wonjun Kang, Luca Manolache, Michael W. Mahoney, Kurt Keutzer, Amir Gholami. Arxiv 2025.

APB: Accelerating Distributed Long-Context Inference by Passing Compressed Context Blocks across GPUs. Yuxiang Huang, Mingye Li, Xu Han, Chaojun Xiao, Weilin Zhao, Sun Ao, Hao Zhou, Jie Zhou, Zhiyuan Liu, Maosong Sun. Arxiv 2025.

TTKV: Temporal-Tiered KV Cache for Long-Context LLM Inference. Gradwell Dzikanyanga, Weihao Yang, Hao Huang, Donglei Wu, Shihao Wang, Wen Xia, Sanjeeb K C. Arxiv 2026.

KV Cache Offloading for Context-Intensive Tasks. Andrey Bocharnikov, Ivan Ermakov, Denis Kuznedelev, Vyacheslav Zhdanovskiy, Yegor Yershov. Arxiv 2026.

Infinite-LLM: Efficient LLM Service for Long Context with DistAttention and Distributed KVCache. Bin Lin, Tao Peng, Chen Zhang, Minmin Sun, Lanbo Li, Hanyu Zhao, Wencong Xiao, Qi Xu, Xiafei Qiu, Shen Li, Zhigang Ji, Yong Li, Wei Lin. Arxiv 2024.

SeKV: Resolution-Adaptive KV Cache with Hierarchical Semantic Memory for Long-Context LLM Inference. Amirhossein Abaskohi, Giuseppe Carenini, Peter West, Yuhang He. Arxiv 2026.

3.4 Architectural KV Reduction & Cache Sharing

Reducing Transformer Key-Value Cache Size with Cross-Layer Attention. William Brandon, Mayank Mishra, Aniruddha Nrusimha, Rameswar Panda, Jonathan Ragan Kelly. Arxiv 2024.

Beyond KV Caching: Shared Attention for Efficient LLMs. Bingli Liao, Danilo Vasconcellos Vargas. Arxiv 2024.

Cross-layer Attention Sharing for Large Language Models. Yongyu Mu, Yuzhang Wu, Yuchun Fan, Chenglong Wang, Hengyu Li, Qiaozhi He, Murun Yang, Tong Xiao, Jingbo Zhu. Arxiv 2024.

A Systematic Study of Cross-Layer KV Sharing for Efficient LLM Inference. You Wu, Haoyi Wu, Kewei Tu. Arxiv 2024.

KVSharer: Efficient Inference via Layer-Wise Dissimilar KV Cache Sharing. Yifei Yang, Zouying Cao, Qiguang Chen, Libo Qin, Dongjie Yang, Hai Zhao, Zhi Chen. Arxiv 2024.

Cross-Self KV Cache Pruning for Efficient Vision-Language Inference. Xiaohuan Pei, Tao Huang, Chang Xu. Arxiv 2024.

KVLink: Accelerating Large Language Models via Efficient KV Cache Reuse. Jingbo Yang, Bairu Hou, Wei Wei, Yujia Bao, Shiyu Changi. Arxiv 2025.

KVShare: Semantic-Aware Key-Value Cache Sharing for Efficient Large Language Model Inference. Huan Yang, Renji Zhang, Deyu Zhang. Arxiv 2025.

xKV: Cross-Layer SVD for KV-Cache Compression. Chi-Chih Chang, Chien-Yu Lin, Yash Akhauri, Wei-Cheng Lin, Kai-Chiang Wu, Luis Ceze, Mohamed S. Abdelfattah. Arxiv 2025.

Mixture of Weight-shared Heterogeneous Group Attention Experts for Dynamic Token-wise KV Optimization. Guanghui Song, Dongping Liao, Yiren Zhao, Kejiang Ye, Cheng-zhong Xu, Xitong Gao. Arxiv 2025.

Krul: Efficient State Restoration for Multi-turn Conversations with Dynamic Cross-layer KV Sharing. Junyi Wen, Junyuan Liang, Zicong Hong, Wuhui Chen, Zibin Zheng. Arxiv 2025.

Sparse Attention across Multiple-context KV Cache. Ziyi Cao, Qingyi Si, Jingbin Zhang, Bingquan Liu. Arxiv 2025.

X-EcoMLA: Upcycling Pre-Trained Attention into MLA for Efficient and Extreme KV Compression. Guihong Li, Mehdi Rezagholizadeh, Mingyu Yang, Vikram Appia, Emad Barsoum. Arxiv 2025.

GTA: Grouped-head latenT Attention. Luoyang Sun, Jiwen Jiang, Cheng Deng, Xinjian Wu, Haifeng Zhang, Lei Chen, Lionel Ni, Jun Wang. Arxiv 2025.

You Only Cache Once: Decoder-Decoder Architectures for Language Models. Yutao Sun, Li Dong, Yi Zhu, Shaohan Huang, Wenhui Wang, Shuming Ma, Quanlu Zhang, Jianyong Wang, Furu Wei. Arxiv 2024.

GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints. Joshua Ainslie, James Lee-Thorp, Michiel de Jong, Yury Zemlyanskiy, Federico Lebrón, Sumit Sanghai. Arxiv 2023.

DeepSeek-V2: A Strong, Economical, and Efficient Mixture-of-Experts Language Model. DeepSeek-AI. Arxiv 2024.

DeepSeek-V3 Technical Report. DeepSeek-AI, Aixin Liu, Bei Feng, Bing Xue, Bingxuan Wang, Bochao Wu, Chengda Lu, Chenggang Zhao, Chengqi Deng, Chenyu Zhang, Chong Ruan, Damai Dai, Daya Guo, Dejian Yang, Deli Chen, Dongjie Ji, Erhang Li, Fangyun Lin, Fucong Dai, Fuli Luo, Guangbo Hao, Guanting Chen, Guowei Li, H. Zhang, Han Bao, Hanwei Xu, Haocheng Wang, Haowei Zhang, Honghui Ding, Huajian Xin, Huazuo Gao, Hui Li, Hui Qu, J.L. Cai, Jian Liang, Jianzhong Guo, Jiaqi Ni, Jiashi Li, Jiawei Wang, Jin Chen, Jingchang Chen, Jingyang Yuan, Junjie Qiu, Junlong Li, Junxiao Song, Kai Dong, Kai Hu, Kaige Gao, Kang Guan, Kexin Huang, Kuai Yu, Lean Wang, Lecong Zhang, Lei Xu, Leyi Xia, Liang Zhao, Litong Wang, Liyue Zhang, Meng Li, Miaojun Wang, Mingchuan Zhang, Minghua Zhang, Minghui Tang, Mingming Li, Ning Tian, Panpan Huang, Peiyi Wang, Peng Zhang, Qiancheng Wang, Qihao Zhu, Qinyu Chen, Qiushi Du, R.J. Chen, R.L. Jin, Ruiqi Ge, Ruisong Zhang, Ruizhe Pan, Runji Wang, Runxin Xu, Ruoyu Zhang, Ruyi Chen, S.S. Li, Shanghao Lu, Shangyan Zhou, Shanhuang Chen, Shaoqing Wu, Shengfeng Ye, Shengfeng Ye, Shirong Ma, Shiyu Wang, Shuang Zhou, Shuiping Yu, Shunfeng Zhou, Shuting Pan, T. Wang, Tao Yun, Tian Pei, Tianyu Sun, W.L. Xiao, Wangding Zeng et al. (100 additional authors not shown). Arxiv 2025.

Layer-Condensed KV Cache for Efficient Inference of Large Language Models. Haoyi Wu, Kewei Tu. ACL 2024.

Slim attention: cut your context memory in half without loss of accuracy -- K-cache is all you need for MHA. Nils Graef, Andrew Wasielewski. Arxiv 2025.

Smarter and Cheaper at Once: Byte-Exact KV-Cache Grafting Turns a Frozen Small Model into a Verified-Knowledge Flywheel. Sietse Schelpe. Arxiv 2026.

4. Recurrent Transformers

Transformer-XL: Attentive language models beyond a fixed-length context. Zihang Dai, Zhilin Yang, Yiming Yang, Jaime Carbonell, Quoc V. Le, Ruslan Salakhutdinov. ACL 2019.

Compressive Transformers for Long-Range Sequence Modelling. Jack W. Rae, Anna Potapenko, Siddhant M. Jayakumar, Timothy P. Lillicrap. Arxiv 2019.

Memformer: The memory-augmented transformer. Qingyang Wu, Zhenzhong Lan, Kun Qian, Jing Gu, Alborz Geramifard, Zhou Yu. Arxiv 2020.

ERNIE-Doc: A Retrospective Long-Document Modeling Transformer. SiYu Ding, Junyuan Shang, Shuohuan Wang, Yu Sun, Hao Tian, Hua Wu, Haifeng Wang. ACL-IJCNLP 2021.

Memorizing Transformers. Yuhuai Wu, Markus N. Rabe, DeLesley Hutchins, Christian Szegedy. Arxiv 2022.

Recurrent Attention Networks for Long-text Modeling. Xianming Li, Zongxi Li, Xiaotian Luo, Haoran Xie, Xing Lee, Yingbin Zhao, Fu Lee Wang, Qing Li. ACL 2023.

RWKV: Reinventing RNNs for the Transformer Era. Bo Peng, Eric Alcaide, Quentin Anthony, Alon Albalak, Samuel Arcadinho, Huanqi Cao, Xin Cheng, Michael Chung, Matteo Grella, Kranthi Kiran GV, Xuzheng He, Haowen Hou, Przemyslaw Kazienko, Jan Kocon, Jiaming Kong, Bartlomiej Koptyra, Hayden Lau, Krishna Sri Ipsit Mantri, Ferdinand Mom, Atsushi Saito, Xiangru Tang, Bolun Wang, Johan S. Wind, Stansilaw Wozniak, Ruichong Zhang, Zhenyuan Zhang, Qihang Zhao, Peng Zhou, Jian Zhu, Rui-Jie Zhu. Arxiv 2023.
       

Segmented Recurrent Transformer: An Efficient Sequence-to-Sequence Model. Yinghan Long, Sayeed Shafayet Chowdhury, Kaushik Roy. Arxiv 2023.

Scaling Transformer to 1M tokens and beyond with RMT. Aydar Bulatov, Yuri Kuratov, Mikhail S. Burtsev. Arxiv 2023.

Block-Recurrent Transformers. DeLesley Hutchins, Imanol Schlag, Yuhuai Wu, Ethan Dyer, Behnam Neyshabur. Arxiv 2023.

TRAMS: Training-free Memory Selection for Long-range Language Modeling. Haofei Yu, Cunxiang Wang, Yue Zhang, Wei Bi. Arxiv 2023.

Griffin: Mixing Gated Linear Recurrences with Local Attention for Efficient Language Models. Soham De, Samuel L. Smith, Anushan Fernando, Aleksandar Botev, George Cristian-Muraru, Albert Gu, Ruba Haroun, Leonard Berrada, Yutian Chen, Srivatsan Srinivasan, Guillaume Desjardins, Arnaud Doucet, David Budden, Yee Whye Teh, Razvan Pascanu, Nando De Freitas, Caglar Gulcehre. Arxiv 2024.

Eagle and Finch: RWKV with Matrix-Valued States and Dynamic Recurrence. Bo Peng, Daniel Goldstein, Quentin Anthony, Alon Albalak, Eric Alcaide, Stella Biderman, Eugene Cheah, Teddy Ferdinan, Haowen Hou, Przemysław Kazienko, Kranthi Kiran GV, Jan Kocoń, Bartłomiej Koptyra, Satyapriya Krishna, Ronald McClelland Jr., Niklas Muennighoff, Fares Obeid, Atsushi Saito, Guangyu Song, Haoqin Tu, Stanisław Woźniak, Ruichong Zhang, Bingchen Zhao, Qihang Zhao, Peng Zhou, Jian Zhu, Rui-Jie Zhu. Arxiv 2024.
       
       

Leave No Context Behind: Efficient Infinite Context Transformers with Infini-attention. Tsendsuren Munkhdalai, Manaal Faruqui, Siddharth Gopal. Arxiv 2024.

RecurrentGemma: Moving Past Transformers for Efficient Open Language Models. Aleksandar Botev, Soham De, Samuel L Smith, Anushan Fernando, George-Cristian Muraru, Ruba Haroun, Leonard Berrada, Razvan Pascanu, Pier Giuseppe Sessa, Robert Dadashi, Léonard Hussenot, Johan Ferret, Sertan Girgin, Olivier Bachem, Alek Andreev, Kathleen Kenealy, Thomas Mesnard, Cassidy Hardin, Surya Bhupatiraju, Shreya Pathak, Laurent Sifre, Morgane Rivière, Mihir Sanjay Kale, Juliette Love, Pouya Tafti, Armand Joulin, Noah Fiedel, Evan Senter, Yutian Chen, Srivatsan Srinivasan, Guillaume Desjardins, David Budden, Arnaud Doucet, Sharad Vikram, Adam Paszke, Trevor Gale, Sebastian Borgeaud, Charlie Chen, Andy Brock, Antonia Paterson, Jenny Brennan, Meg Risdal, Raj Gundluru, Nesh Devanathan, Paul Mooney, Nilay Chauhan, Phil Culliton, Luiz GUStavo Martins, Elisa Bandy, David Huntsperger, Glenn Cameron, Arthur Zucker, Tris Warkentin, Ludovic Peran, Minh Giang, Zoubin Ghahramani, Clément Farabet, Koray Kavukcuoglu, Demis Hassabis, Raia Hadsell, Yee Whye Teh, Nando de Frietas. Arxiv 2024.

Linearizing Large Language Models. Jean Mercat, Igor Vasiljevic, Sedrick Keh, Kushal Arora, Achal Dave, Adrien Gaidon, Thomas Kollar. Arxiv 2024.

VisualRWKV: Exploring Recurrent Neural Networks for Visual Language Models. Haowen Hou, Peigen Zeng, Fei Ma, Fei Richard Yu. Arxiv 2024.

Just read twice: closing the recall gap for recurrent language models. Simran Arora, Aman Timalsina, Aaryan Singhal, Benjamin Spector, Sabri Eyuboglu, Xinyi Zhao, Ashish Rao, Atri Rudra, Christopher Ré. Arxiv 2024.

Associative Recurrent Memory Transformer. Ivan Rodkin, Yuri Kuratov, Aydar Bulatov, Mikhail Burtsev. ICML 2024 Workshop.

GoldFinch: High Performance RWKV/Transformer Hybrid with Linear Pre-Fill and Extreme KV-Cache Compression. Daniel Goldstein, Fares Obeid, Eric Alcaide, Guangyu Song, Eugene Cheah. Arxiv 2024.

Analysis of Argument Structure Constructions in a Deep Recurrent Language Model. Pegah Ramezani, Achim Schilling, Patrick Krauss. Arxiv 2024.

xLSTM 7B: A Recurrent LLM for Fast and Efficient Inference. Maximilian Beck, Korbinian Pöppel, Phillip Lippe, Richard Kurle, Patrick M. Blies, Günter Klambauer, Sebastian Böck, Sepp Hochreiter. Arxiv 2025.

EdgeInfinite: A Memory-Efficient Infinite-Context Transformer for Edge Devices. Jiyu Chen, Shuang Peng, Daxiong Luo, Fan Yang, Renshou Wu, Fangyuan Li, Xiaoxin Chen. ACL 2025.

Artificial Hippocampus Networks for Efficient Long-Context Modeling Yunhao Fang, Weihao Yu, Shu Zhong, Qinghao Ye, Xuehan Xiong, Lai Wei. Arxiv 2025.

RWKV-X: A Linear Complexity Hybrid Language Model. Haowen Hou, Zhiyi Huang, Kaifeng Tan, Rongchang Lu, Fei Richard Yu. Arxiv 2025.

xLSTM: Extended Long Short-Term Memory. Maximilian Beck, Korbinian Pöppel, Markus Spanring, Andreas Auer, Oleksandra Prudnikova, Michael Kopp, Günter Klambauer, Johannes Brandstetter, Sepp Hochreiter. Arxiv 2024.

Hierarchical Neural Network Approaches for Long Document Classification. Snehal Khandve, Vedangi Wagh, Apurva Wani, Isha Joshi, Raviraj Joshi. ICML 2022.

Hi-transformer: Hierarchical interactive transformer for efficient and effective long document modeling. Chuhan Wu, Fangzhao Wu, Tao Qi, Yongfeng Huang. ACL-IJCNLP 2021

Tensor Memory: Fixed-Size Recurrent State for Long-Horizon Transformers. Kabir Swain, Sijie Han, Daniel Karl I. Weidele, Mauro Martino, Antonio Torralba. Arxiv 2026.

Parallel Causal Associative Fields: Gated Sparse Memory for Long-Context Language Modeling. Muhammad Ahmed. Arxiv 2026.

Tapered Language Models. Reza Bayat, Ali Behrouz, Aaron Courville. Arxiv 2026.

5. State Space Models & Hybrids

Mamba: Linear-Time Sequence Modeling with Selective State Spaces. Albert Gu, Tri Dao. Arxiv 2023.

MoE-Mamba: Efficient Selective State Space Models with Mixture of Experts. Maciej Pióro, Kamil Ciebiera, Krystian Król, Jan Ludziejewski, Sebastian Jaszczur. Arxiv 2024.

MambaByte: Token-free Selective State Space Model. Junxiong Wang, Tushaar Gangavarapu, Jing Nathan Yan, Alexander M Rush. Arxiv 2024.

LOCOST: State-Space Models for Long Document Abstractive Summarization. Florian Le Bronnec, Song Duong, Mathieu Ravaut, Alexandre Allauzen, Nancy F. Chen, Vincent Guigue, Alberto Lumbreras, Laure Soulier, Patrick Gallinari. Arxiv 2024.

State Space Models as Foundation Models: A Control Theoretic Overview. Carmen Amo Alonso, Jerome Sieber, Melanie N. Zeilinger. Arxiv 2024.

Jamba: A Hybrid Transformer-Mamba Language Model. Opher Lieber, Barak Lenz, Hofit Bata, Gal Cohen, Jhonathan Osin, Itay Dalmedigos, Erez Safahi, Shaked Meirom, Yonatan Belinkov, Shai Shalev-Shwartz, Omri Abend, Raz Alon, Tomer Asida, Amir Bergman, Roman Glozman, Michael Gokhman, Avashalom Manevich, Nir Ratner, Noam Rozen, Erez Shwartz, Mor Zusman, Yoav Shoham. Arxiv 2024.

Robustifying State-space Models for Long Sequences via Approximate Diagonalization. Annan Yu, Arnur Nigmetov, Dmitriy Morozov, Michael W. Mahoney, N. Benjamin Erichson. ICLR 2024 Spotlight.

Zamba: A Compact 7B SSM Hybrid Model. Paolo Glorioso, Quentin Anthony, Yury Tokpanov, James Whittington, Jonathan Pilault, Adam Ibrahim, Beren Millidge. Arxiv 2024.

Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality. Tri Dao, Albert Gu. Arxiv 2024.

Samba: Simple Hybrid State Space Models for Efficient Unlimited Context Language Modeling. Liliang Ren, Yang Liu, Yadong Lu, Yelong Shen, Chen Liang, Weizhu Chen. Arxiv 2024.

An Empirical Study of Mamba-based Language Models. Roger Waleffe, Wonmin Byeon, Duncan Riach, Brandon Norick, Vijay Korthikanti, Tri Dao, Albert Gu, Ali Hatamizadeh, Sudhakar Singh, Deepak Narayanan, Garvit Kulshreshtha, Vartika Singh, Jared Casper, Jan Kautz, Mohammad Shoeybi, Bryan Catanzaro. Arxiv 2024.

B'MOJO: Hybrid State Space Realizations of Foundation Models with Eidetic and Fading Memory. Luca Zancato, Arjun Seshadri, Yonatan Dukler, Aditya Golatkar, Yantao Shen, Benjamin Bowman, Matthew Trager, Alessandro Achille, Stefano Soatto. Arxiv 2024.

MambaForGCN: Enhancing Long-Range Dependency with State Space Model and Kolmogorov-Arnold Networks for Aspect-Based Sentiment Analysis. Adamu Lawan, Juhua Pu, Haruna Yunusa, Aliyu Umar, Muhammad Lawan. Arxiv 2024.

ML-Mamba: Efficient Multi-Modal Large Language Model Utilizing Mamba-2. Wenjun Huang, Jianguo Hu. Arxiv 2024.

Jamba-1.5: Hybrid Transformer-Mamba Models at Scale. Jamba Team: Barak Lenz, Alan Arazi, Amir Bergman, Avshalom Manevich, Barak Peleg, Ben Aviram, Chen Almagor, Clara Fridman, Dan Padnos, Daniel Gissin, Daniel Jannai, Dor Muhlgay, Dor Zimberg, Edden M Gerber, Elad Dolev, Eran Krakovsky, Erez Safahi, Erez Schwartz, Gal Cohen, Gal Shachaf, Haim Rozenblum, Hofit Bata, Ido Blass, Inbal Magar, Itay Dalmedigos, Jhonathan Osin, Julie Fadlon, Maria Rozman, Matan Danos, Michael Gokhman, Mor Zusman, Naama Gidron, Nir Ratner, Noam Gat, Noam Rozen, Oded Fried, Ohad Leshno, Omer Antverg, Omri Abend, Opher Lieber, Or Dagan, Orit Cohavi, Raz Alon, Ro'i Belson, Roi Cohen, Rom Gilad, Roman Glozman, Shahar Lev, Shaked Meirom, Tal Delbari, Tal Ness, Tomer Asida, Tom Ben Gal, Tom Braude, Uriya Pumerantz, Yehoshua Cohen, Yonatan Belinkov, Yuval Globerson, Yuval Peleg Levy, Yoav Shoham. Arxiv 2024.

Dynamic Chunking for End-to-End Hierarchical Sequence Modeling. Sukjun Hwang, Brandon Wang, Albert Gu. Arxiv 2025.

SpikingSSMs: Learning Long Sequences with Sparse and Parallel Spiking State Space Models. Shuaijie Shen, Chao Wang, Renzhuo Huang, Yan Zhong, Qinghai Guo, Zhichao Lu, Jianguo Zhang, Luziwei Leng. Arxiv 2024.

ReMamba: Equip Mamba with Effective Long-Sequence Modeling. Danlong Yuan, Jiahao Liu, Bei Li, Huishuai Zhang, Jingang Wang, Xunliang Cai, Dongyan Zhao. Arxiv 2024.

Stuffed Mamba: State Collapse and State Capacity of RNN-Based Long-Context Modeling. Yingfa Chen, Xinrong Zhang, Shengding Hu, Xu Han, Zhiyuan Liu, Maosong Sun. Arxiv 2024.

Taipan: Efficient and Expressive State Space Language Models with Selective Attention. Chien Van Nguyen, Huy Huu Nguyen, Thang M. Pham, Ruiyi Zhang, Hanieh Deilamsalehy, Puneet Mathur, Ryan A. Rossi, Trung Bui, Viet Dac Lai, Franck Dernoncourt, Thien Huu Nguyen. Arxiv 2024.

Rethinking Token Reduction for State Space Models. Zheng Zhan, Yushu Wu, Zhenglun Kong, Changdi Yang, Yifan Gong, Xuan Shen, Xue Lin, Pu Zhao, Yanzhi Wang. EMNLP 2024.

Attamba: Attending To Multi-Token States. Yash Akhauri, Safeen Huda, Mohamed S. Abdelfattah. Arxiv 2024.

Gated Delta Networks: Improving Mamba2 with Delta Rule. Songlin Yang, Jan Kautz, Ali Hatamizadeh. Arxiv 2024.

SSMLoRA: Enhancing Low-Rank Adaptation with State Space Model. Jiayang Yu, Yihang Zhang, Bin Wang, Peiqin Lin, Yongkang Liu, Shi Feng. NAACL 2025.

S2TX: Cross-Attention Multi-Scale State-Space Transformer for Time Series Forecasting. Zihao Wu, Juncheng Dong, Haoming Yang, Vahid Tarokh. Arxiv 2025.

CacheMamba: Popularity Prediction for Mobile Edge Caching Networks via Selective State Spaces. Ghazaleh Kianfar, Zohreh Hajiakhondi-Meybodi, Arash Mohammadi. Arxiv 2025.

M1: Towards Scalable Test-Time Compute with Mamba Reasoning Models. Junxiong Wang, Wen-Ding Li, Daniele Paliotta, Daniel Ritter, Alexander M. Rush, Tri Dao. Arxiv 2025.

LongMamba: Enhancing Mamba's Long Context Capabilities via Training-Free Receptive Field Enlargement. Zhifan Ye, Kejing Xia, Yonggan Fu, Xin Dong, Jihoon Hong, Xiangchi Yuan, Shizhe Diao, Jan Kautz, Pavlo Molchanov, Yingyan Celine Lin. Arxiv 2025.

Zebra-Llama: Towards Extremely Efficient Hybrid Models. Mingyu Yang, Mehdi Rezagholizadeh, Guihong Li, Vikram Appia, Emad Barsoum. Arxiv 2025.

Sparsified State-Space Models are Efficient Highway Networks. Woomin Song, Jihoon Tack, Sangwoo Mo, Seunghyuk Oh, Jinwoo Shin. TMLR 2025.

Don't Pay Attention. Mohammad Hammoud, Devang Acharya. Arxiv 2025.

A Systematic Analysis of Hybrid Linear Attention. Dustin Wang, Rui-Jie Zhu, Steven Abreu, Yong Shan, Taylor Kergan, Yuqi Pan, Yuhong Chou, Zheng Li, Ge Zhang, Wenhao Huang, Jason Eshraghian. Arxiv 2025.

Gated Associative Memory: A Parallel O(N) Architecture for Efficient Sequence Modeling. Rishiraj Acharya. Arxiv 2025.

Mamba Modulation: On the Length Generalization of Mamba. Peng Lu, Jerry Huang, Qiuhao Zeng, Xinyu Wang, Boxing Wang, Philippe Langlais, Yufei Cui. NeurIPS 2025.

State Space Model for New-Generation Network Alternative to Transformers: A Survey. Xiao Wang, Shiao Wang, Yuhe Ding, Yuehang Li, Wentao Wu, Yao Rong, Weizhe Kong, Ju Huang, Shihao Li, Haoxiang Yang, Ziwen Wang, Bo Jiang, Chenglong Li, Yaowei Wang, Yonghong Tian, Jin Tang. Arxiv 2024.

A Survey of RWKV. Zhiyuan Li, Tingyu Xia, Yi Chang, Yuan Wu. Arxiv 2024.

Technologies on Effectiveness and Efficiency: A Survey of State Spaces Models. Xingtai Lv, Youbang Sun, Kaiyan Zhang, Shang Qu, Xuekai Zhu, Yuchen Fan, Yi Wu, Ermo Hua, Xinwei Long, Ning Ding, Bowen Zhou. Arxiv 2025.

A Survey on Structured State Space Sequence (S4) Models. Shriyank Somvanshi, Md Monzurul Islam, Mahmuda Sultana Mimi, Sazzad Bin Bashar Polock, Gaurab Chhetri, Subasish Das. Arxiv 2025.

SANA-Video 2.0: Hybrid Linear Attention with Attention Residuals for Efficient Video Generation. Junsong Chen, Jincheng Yu, Yitong Li, Shuchen Xue, Haozhe Liu, Jingyu Xin, Yuyang Zhao, Tian Ye, Zhangjie Wu, Zian Wang, Daquan Zhou, Ping Luo, Song Han, Enze Xie. Arxiv 2026.

Morphing into Hybrid Attention Models. Disen Lan, Jianbin Zheng, Yuxi Ren, Xin Xia, Xuanda Wang, Xuefeng Xiao, Xipeng Qiu, Yu Cheng. Arxiv 2026.

ATMA: Length-Invariant Language Modeling via Polar Attention and Gated-Delta Compression Memory. Habibullah Akbar. Arxiv 2026.

HydraHead: From Head-Level Functional Heterogeneity to Specialized Attention Hybridization. Zhentao Tan, Wei Chen, Jingyi Shen, Yao Liu, Xu Shen, Yue Wu, Jieping Ye. Arxiv 2026.

Long-Context Modeling via GSS-Transformer Hybrid Architecture with Learnable Mixing. Kuzey Torlak, Hüseyin Arda Arslan, Anıl Dervişoğlu, Beyza Nur Deniz, Onur Boyar. Arxiv 2026.

Attention Amnesia in Hybrid LLMs: When CoT Fine-Tuning Breaks Long-Range Recall, and How to Fix It. Xinyu Zhou, Boyu Zhu, Yi Xu, Zhiwei Li, Yingfa Chen, Huiming Wang, Zhijiang Guo. Arxiv 2026.

6. Position Encoding & Length Extrapolation
6.1 Positional Encoding Variants

RoFormer: Enhanced Transformer with Rotary Position Embedding. Jianlin Su, Yu Lu, Shengfeng Pan, Ahmed Murtadha, Bo Wen, Yunfeng Liu. Arxiv 2021.

KERPLE: Kernelized Relative Positional Embedding for Length Extrapolation. Ta-Chung Chi, Ting-Han Fan, Peter J. Ramadge, Alexander I. Rudnicky. Arxiv 2022.

Randomized Positional Encodings Boost Length Generalization of Transformers. Anian Ruoss, Grégoire Delétang, Tim Genewein, Jordi Grau-Moya, Róbert Csordás, Mehdi Bennani, Shane Legg, Joel Veness. ACL 2023.

The Impact of Positional Encoding on Length Generalization in Transformers. Amirhossein Kazemnejad, Inkit Padhi, Karthikeyan Natesan Ramamurthy, Payel Das, Siva Reddy. Arxiv 2023.

Two Stones Hit One Bird: Bilevel Positional Encoding for Better Length Extrapolation. Zhenyu He, Guhao Feng, Shengjie Luo, Kai Yang, Di He, Jingjing Xu, Zhi Zhang, Hongxia Yang, Liwei Wang. ICML 2024.

Found in the Middle: How Language Models Use Long Contexts Better via Plug-and-Play Positional Encoding. Zhenyu Zhang, Runjin Chen, Shiwei Liu, Zhewei Yao, Olatunji Ruwase, Beidi Chen, Xiaoxia Wu, Zhangyang Wang. Arxiv 2024.

DAPE: Data-Adaptive Positional Encoding for Length Extrapolation. Chuanyang Zheng, Yihang Gao, Han Shi, Minbin Huang, Jingyao Li, Jing Xiong, Xiaozhe Ren, Michael Ng, Xin Jiang, Zhenguo Li, Yu Li. NeurIPS 2024.

Contextual Position Encoding: Learning to Count What's Important. Olga Golovneva, Tianlu Wang, Jason Weston, Sainbayar Sukhbaatar. Arxiv 2024.

Position Coupling: Improving Length Generalization of Arithmetic Transformers Using Task Structure. Hanseul Cho, Jaeyoung Cha, Pranjal Awasthi, Srinadh Bhojanapalli, Anupam Gupta, Chulhee Yun. NeurIPS 2024.

An Efficient Recipe for Long Context Extension via Middle-Focused Positional Encoding. Tong Wu, Yanpeng Zhao, Zilong Zheng. NeurIPS 2024.

3D-RPE: Enhancing Long-Context Modeling Through 3D Rotary Position Encoding. Xindian Ma, Wenyuan Liu, Peng Zhang, Nan Xu. Arxiv 2024.

DAPE V2: Process Attention Score as Feature Map for Length Extrapolation. Chuanyang Zheng, Yihang Gao, Han Shi, Jing Xiong, Jiankai Sun, Jingyao Li, Minbin Huang, Xiaozhe Ren, Michael Ng, Xin Jiang, Zhenguo Li, Yu Li. Arxiv 2024.

HoPE (NoDecay): A Novel Positional Encoding Without Long-Term Decay for Enhanced Context Awareness and Extrapolation. Yuhan Chen, Ang Lv, Jian Luan, Bin Wang, Wei Liu. Arxiv 2024.

Circuit Complexity Bounds for RoPE-based Transformer Architecture. Bo Chen, Xiaoyu Li, Yingyu Liang, Jiangxuan Long, Zhenmei Shi, Zhao Song. Arxiv 2024.

DINT Transformer. Yueyang Cang, Yuhang Liu, Xiaoteng Zhang, Erlu Zhao, Li Shi. Arxiv 2025.

The Rotary Position Embedding May Cause Dimension Inefficiency in Attention Heads for Long-Distance Retrieval. Ting-Rui Chiang, Dani Yogatama. Arxiv 2025.

Forgetting Transformer: Softmax Attention with a Forget Gate. Zhixuan Lin, Evgenii Nikishin, Xu Owen He, Aaron Courville. ICLR 2025.

Layer-Specific Scaling of Positional Encodings for Superior Long-Context Modeling. Zhenghua Wang, Yiran Ding, Changze Lv, Zhibo Xu, Tianlong Li, Tianyuan Shi, Xiaoqing Zheng, Xuanjing Huang. Arxiv 2025.

SWAN-GPT: An Efficient and Scalable Approach for Long-Context Language Modeling. Krishna C. Puvvada, Faisal Ladhak, Santiago Akle Serrano, Cheng-Ping Hsieh, Shantanu Acharya, Somshubra Majumdar, Fei Jia, Samuel Kriman, Simeng Sun, Dima Rekesh, Boris Ginsburg. Arxiv 2025.

Effective Length Extrapolation via Dimension-Wise Positional Embeddings Manipulation. Yi Lu, Wanxu Zhao, Xin Zhou, Chenxin An, Chenglong Wang, Shuo Li, Yuming Yang, Jun Zhao, Tao Ji, Tao Gui, Qi Zhang, Xuanjing Huang. Arxiv 2025.

Mitigating Posterior Salience Attenuation in Long-Context LLMs with Positional Contrastive Decoding. Zikai Xiao, Ziyang Wang, Wen Ma, Yan Zhang, Wei Shen, Yan Wang, Luqi Gong, Zuozhu Liu. Arxiv 2025.

Bayesian Attention Mechanism: A Probabilistic Framework for Positional Encoding and Context Length Extrapolation. Arthur S. Bianchessi, Rodrigo C. Barros, Lucas S. Kupssinskü Arxiv 2025.

HoPE (Hyperbolic): Hyperbolic Rotary Positional Encoding for Stable Long-Range Dependency Modeling in Large Language Models. Chang Dai, Hongyu Shan, Mingyang Song, Di Liang. Arxiv 2025.

Positional Encoding via Token-Aware Phase Attention. Yu, Wang, Sheng Shen, Rémi Munos, Hongyuan Zhan, Yuandong Tian. Arxiv 2025.

RePo: Language Models with Context Re-Positioning. Huayang Li, Tianyu Zhao, Richard Sproat. Arxiv 2025.

Length Generalization of Causal Transformers without Position Encoding. Jie Wang, Tao Ji, Yuanbin Wu, Hang Yan, Tao Gui, Qi Zhang, Xuanjing Huang, Xiaoling Wang. Arxiv 2024.

Rope to Nope and Back Again: A New Hybrid Attention Strategy. Bowen Yang, Bharat Venkitesh, Dwarak Talupuru, Hangyu Lin, David Cairuz, Phil Blunsom, Acyr Locatelli. Arxiv 2025.

Extending the Context of Pretrained LLMs by Dropping Their Positional Embeddings (DroPE). Yoav Gelberg, Koshi Eguchi, Takuya Akiba, Edoardo Cetin. Arxiv 2025.

Extensible Embedding: A Flexible Multipler For LLM's Context Length. Ninglu Shao, Shitao Xiao, Zheng Liu, Peitian Zhang. Arxiv 2024.

Base of RoPE Bounds Context Length. Xin Men, Mingyu Xu, Bingning Wang, Qingyu Zhang, Hongyu Lin, Xianpei Han, Weipeng Chen. Arxiv 2024.

Periodic RoPE for Infinite Context LLMs. Simin Huo. Arxiv 2026.

6.2 YaRN / NTK / Position Interpolation

Extending Context Window of Large Language Models via Positional Interpolation. Shouyuan Chen, Sherman Wong, Liangjian Chen, Yuandong Tian. Arxiv 2023.

YaRN: Efficient Context Window Extension of Large Language Models. Bowen Peng, Jeffrey Quesnelle, Honglu Fan, Enrico Shippole. Arxiv 2023.

Scaling Laws of RoPE-based Extrapolation. Xiaoran Liu, Hang Yan, Shuo Zhang, Chenxin An, Xipeng Qiu, Dahua Lin. Arxiv 2023.

LongRoPE: Extending LLM ContextWindow Beyond 2 Million Tokens. Yiran Ding, Li Lyna Zhang, Chengruidong Zhang, Yuanyuan Xu, Ning Shang, Jiahang Xu, Fan Yang, Mao Yang. Arxiv 2024.

CLEX: Continuous Length Extrapolation for Large Language Models. Guanzheng Chen, Xin Li, Zaiqiao Meng, Shangsong Liang, Lidong Bing. Arxiv 2023.

Resonance RoPE: Improving Context Length Generalization of Large Language Models. Suyuchen Wang, Ivan Kobyzev, Peng Lu, Mehdi Rezagholizadeh, Bang Liu. Arxiv 2024.

A Training-Free Length Extrapolation Approach for LLMs: Greedy Attention Logit Interpolation (GALI). Yan Li, Tianyi Zhang, Zechuan Li, Soyeon Caren Han. Arxiv 2025.

LongRoPE2: Near-Lossless LLM Context Window Scaling. Ning Shang, Li Lyna Zhang, Siyuan Wang, Gaokai Zhang, Gilsinia Lopez, Fan Yang, Weizhu Chen, Mao Yang. Arxiv 2025.

6.3 Length Extrapolation & Inference-Time Context Extension

Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation. Ofir Press, Noah A. Smith, Mike Lewis. ICLR 2022.

Dissecting Transformer Length Extrapolation via the Lens of Receptive Field Analysis. Ta-Chung Chi, Ting-Han Fan, Alexander I. Rudnicky, Peter J. Ramadge. ACL 2023.

A Length-Extrapolatable Transformer. Yutao Sun, Li Dong, Barun Patra, Shuming Ma, Shaohan Huang, Alon Benhaim, Vishrav Chaudhary, Xia Song, Furu Wei. ACL 2023.

Exploring Transformer Extrapolation. Zhen Qin, Yiran Zhong, Hui Deng. Arxiv 2023.

LM-Infinite: Simple On-the-Fly Length Generalization for Large Language Models. Chi Han, Qifan Wang, Wenhan Xiong, Yu Chen, Heng Ji, Sinong Wang. Arxiv 2023.

Attention Alignment and Flexible Positional Embeddings Improve Transformer Length Extrapolation. Ta-Chung Chi,Ting-Han Fan,Alexander I. Rudnicky. Arxiv 2023.

CoCA: Fusing position embedding with Collinear Constrained Attention for fine-tuning free context window extending. Shiyi Zhu, Jing Ye, Wei Jiang, Qi Zhang, Yifan Wu, Jianguo Li. Arxiv 2023.

LLM Maybe LongLM: Self-Extend LLM Context Window Without Tuning. Hongye Jin, Xiaotian Han, Jingfeng Yang, Zhimeng Jiang, Zirui Liu, Chia-Yuan Chang, Huiyuan Chen, Xia Hu. Arxiv 2024.

Transformers Can Achieve Length Generalization But Not Robustly. Yongchao Zhou, Uri Alon, Xinyun Chen, Xuezhi Wang, Rishabh Agarwal, Denny Zhou. Arxiv 2024.

Can't Remember Details in Long Documents? You Need Some R&R. Devanshu Agrawal, Shang Gao, Martin Gajek. Arxiv 2024.

InfLLM: Unveiling the Intrinsic Capacity of LLMs for Understanding Extremely Long Sequences with Training-Free Memory. Chaojun Xiao, Pengle Zhang, Xu Han, Guangxuan Xiao, Yankai Lin, Zhengyan Zhang, Zhiyuan Liu, Song Han, Maosong Sun. Arxiv 2024.

Naive Bayes-based Context Extension for Large Language Models. Jianlin Su, Murtadha Ahmed, Wenbo, Luo Ao, Mingren Zhu, Yunfeng Liu. Arxiv 2024.

Explicitly Encoding Structural Symmetry is Key to Length Generalization in Arithmetic Tasks. Mahdi Sabbaghi, George Pappas, Hamed Hassani, Surbhi Goel. Arxiv 2024.

Mixture of In-Context Experts Enhance LLMs' Long Context Awareness. Hongzhan Lin, Ang Lv, Yuhan Chen, Chen Zhu, Yang Song, Hengshu Zhu, Rui Yan. Arxiv 2024.

Efficient Solutions For An Intriguing Failure of LLMs: Long Context Window Does Not Mean LLMs Can Analyze Long Sequences Flawlessly. Peyman Hosseini, Ignacio Castro, Iacopo Ghinassi, Matthew Purver. Arxiv 2024.

Extending Context Window of Large Language Models from a Distributional Perspective. Yingsheng Wu, Yuxuan Gu, Xiaocheng Feng, Weihong Zhong, Dongliang Xu, Qing Yang, Hongtao Liu, Bing Qin. Arxiv 2024.

Why Does the Effective Context Length of LLMs Fall Short?. Chenxin An, Jun Zhang, Ming Zhong, Lei Li, Shansan Gong, Yao Luo, Jingjing Xu, Lingpeng Kong. Arxiv 2024.

Two are better than one: Context window extension with multi-grained self-injection. Wei Han, Pan Zhou, Soujanya Poria, Shuicheng Yan. Arxiv 2024.

What is Wrong with Perplexity for Long-context Language Modeling?. Lizhe Fang, Yifei Wang, Zhaoyang Liu, Chenheng Zhang, Stefanie Jegelka, Jinyang Gao, Bolin Ding, Yisen Wang. Arxiv 2024.

Transformers Can Do Arithmetic with the Right Embeddings. Sean Michael McLeish, Arpit Bansal, Alex Stein, Neel Jain, John Kirchenbauer, Brian R. Bartoldson, Bhavya Kailkhura, Abhinav Bhatele, Jonas Geiping, Avi Schwarzschild, Tom Goldstein. NeurIPS 2024.

Arithmetic Transformers Can Length-Generalize in Both Operand Length and Count. Hanseul Cho, Jaeyoung Cha, Srinadh Bhojanapalli, Chulhee Yun. Arxiv 2024.

Attention Entropy is a Key Factor: An Analysis of Parallel Context Encoding with Full-attention-based Pre-trained Language Models. Zhisong Zhang, Yan Wang, Xinting Huang, Tianqing Fang, Hongming Zhang, Chenlong Deng, Shuaiyi Li, Dong Yu. Arxiv 2024.

DCIS: Efficient Length Extrapolation of LLMs via Divide-and-Conquer Scaling Factor Search. Lei Yang, Shaoyang Xu, Deyi Xiong. Arxiv 2024.

Information Entropy Invariance: Enhancing Length Extrapolation in Attention Mechanisms. Kewei Li, Yanwen Kong, Yiping Xu, Lan Huang, Ruochi Zhang, Fengfeng Zhou. Arxiv 2025.

SEAL: Scaling to Emphasize Attention for Long-Context Retrieval. Changhun Lee, Jun-gyu Jin, Younghyun Cho, Eunhyeok Park. Arxiv 2025.

Unveiling Simplicities of Attention: Adaptive Long-Context Head Identification. Konstantin Donhauser, Charles Arnal, Mohammad Pezeshki, Vivien Cabannes, David Lopez-Paz, Kartik Ahuja. Arxiv 2025.

ParallelComp: Parallel Long-Context Compressor for Length Extrapolation. Jing Xiong, Jianghan Shen, Chuanyang Zheng, Zhongwei Wan, Chenyang Zhao, Chiwun Yang, Fanghua Ye, Hongxia Yang, Lingpeng Kong, Ngai Wong. ICML 2025.

SELF: Self-Extend the Context Length With Logistic Growth Function. Phat Thanh Dang, Saahil Thoppay, Wang Yang, Qifan Wang, Vipin Chaudhary, Xiaotian Han. Arxiv 2025.

Hierarchical Context Merging: Better Long Context Understanding for Pre-trained LLMs. Woomin Song, Seunghyuk Oh, Sangwoo Mo, Jaehyung Kim, Sukmin Yun, Jung-Woo Ha, Jinwoo Shin. ICLR 2024.

Compress, Gather, and Recompute: REFORMing Long-Context Processing in Transformers. Woomin Song, Sai Muralidhar Jayanthi, Srikanth Ronanki, Kanthashree Mysore Sathyendra, Jinwoo Shin, Aram Galstyan, Shubham Katiyar, Sravan Babu Bodapati. Arxiv 2025.

Causal Attention with Lookahead Keys. Zhuoqing Song, Peng Sun, Huizhuo Yuan, Quanquan Gu. Arxiv 2025.

XL3M: A Training-free Framework for LLM Length Extension Based on Segment-wise Inference. Shengnan Wang, Youhui Bai, Lin Zhang, Pingyi Zhou, Shixiong Zhao, Gong Zhang, Sen Wang, Renhai Chen, Hua Xu, Hongwei Sun. Arxiv 2024.

Soaring from 4K to 400K: Extending LLM's Context with Activation Beacon. Peitian Zhang, Zheng Liu, Shitao Xiao, Ninglu Shao, Qiwei Ye, Zhicheng Dou. Arxiv 2024.

Flexibly Scaling Large Language Models Contexts Through Extensible Tokenization. Ninglu Shao, Shitao Xiao, Zheng Liu, Peitian Zhang. Arxiv 2024.

Self-Guided Test-Time Training for Long-Context LLMs. Xinyu Zhu, Zhe Xu, Xiaohan Wei, Yunchen Pu, Fei Tian, Chonglin Sun, Kaushik Rangadurai, Hua Zhi, Frank Shyu, Sandeep Pandey, Luke Simon, Yu Meng, Xi Liu. Arxiv 2026.

Jet-Long: Efficient Long-Context Extension with Dynamic Bifocal RoPE. Haozhan Tang, Zerui Wang, Yuxian Gu, Song Han, Han Cai. Arxiv 2026.

EndPrompt: Efficient Long-Context Extension via Terminal Anchoring. Han Tian, Luxuan Chen, Xinran Chen, Rui Kong, Fang Wang, Jiamin Chen, Jinman Zhao, Yuchen Li, Jiashu Zhao, Shuaiqiang Wang, Haoyi Xiong, Dawei Yin. Arxiv 2026.

7. Long-Context Training
7.1 Continual Pretraining / Long-SFT
7.1.1 Continual Pretraining & Context Extension

Focused Transformer: Contrastive Training for Context Scaling. Szymon Tworkowski, Konrad Staniszewski, Mikołaj Pacek, Yuhuai Wu, Henryk Michalewski, Piotr Miłoś. Arxiv 2023.

PoSE: Efficient Context Window Extension of LLMs via Positional Skip-wise Training. Dawei Zhu,Nan Yang,Liang Wang,Yifan Song,Wenhao Wu,Furu Wei,Sujian Li. Arxiv 2023.

Structured Packing in LLM Training Improves Long Context Utilization. Konrad Staniszewski, Szymon Tworkowski, Sebastian Jaszczur, Henryk Michalewski, Łukasz Kuciński, Piotr Miłoś. Arxiv 2024.

Extending LLMs' Context Window with 100 Samples. Yikai Zhang, Junlong Li, Pengfei Liu. Arxiv 2024.

E^2-LLM: Efficient and Extreme Length Extension of Large Language Models. Jiaheng Liu, Zhiqi Bai, Yuanxing Zhang, Chenchen Zhang, Yu Zhang, Ge Zhang, Jiakai Wang, Haoran Que, Yukang Chen, Wenbo Su, Tiezheng Ge, Jie Fu, Wenhu Chen, Bo Zheng. Arxiv 2024.

Long-Context Language Modeling with Parallel Context Encoding. Howard Yen, Tianyu Gao, Danqi Chen. ACL 2024.

In-Context Pretraining: Language Modeling Beyond Document Boundaries. Weijia Shi, Sewon Min, Maria Lomeli, Chunting Zhou, Margaret Li, Xi Victoria Lin, Noah A. Smith, Luke Zettlemoyer, Wen-tau Yih, Mike Lewis. ICLR 2024 Spotlight.

Effective Long-Context Scaling of Foundation Models. Wenhan Xiong, Jingyu Liu, Igor Molybog, Hejia Zhang, Prajjwal Bhargava, Rui Hou, Louis Martin, Rashi Rungta, Karthik Abinav Sankararaman, Barlas Oguz, Madian Khabsa, Han Fang, Yashar Mehdad, Sharan Narang, Kshitiz Malik, Angela Fan, Shruti Bhosale, Sergey Edunov, Mike Lewis, Sinong Wang, Hao Ma. Arxiv 2023.

Fewer Truncations Improve Language Modeling. Hantian Ding, Zijian Wang, Giovanni Paolini, Varun Kumar, Anoop Deoras, Dan Roth, Stefano Soatto. Arxiv 2024.

Extending Llama-3's Context Ten-Fold Overnight. Peitian Zhang, Ninglu Shao, Zheng Liu, Shitao Xiao, Hongjin Qian, Qiwei Ye, Zhicheng Dou. Arxiv 2024.

LongSkywork: A Training Recipe for Efficiently Extending Context Length in Large Language Models. Liang Zhao, Tianwen Wei, Liang Zeng, Cheng Cheng, Liu Yang, Peng Cheng, Lijie Wang, Chenxia Li, Xuejie Wu, Bo Zhu, Yimeng Gan, Rui Hu, Shuicheng Yan, Han Fang, Yahui Zhou. Arxiv 2024.

Scaling Granite Code Models to 128K Context. Matt Stallone, Vaibhav Saxena, Leonid Karlinsky, Bridget McGinn, Tim Bula, Mayank Mishra, Adriana Meza Soria, Gaoyuan Zhang, Aditya Prasad, Yikang Shen, Saptha Surendran, Shanmukha Guttula, Hima Patel, Parameswaran Selvam, Xuan-Hong Dang, Yan Koyfman, Atin Sood, Rogerio Feris, Nirmit Desai, David D. Cox, Ruchir Puri, Rameswar Panda. Arxiv 2024.

LongRecipe: Recipe for Efficient Long Context Generalization in Large Language Models. Zhiyuan Hu, Yuliang Liu, Jinman Zhao, Suyuchen Wang, Yan Wang, Wei Shen, Qing Gu, Anh Tuan Luu, See-Kiong Ng, Zhiwei Jiang, Bryan Hooi. Arxiv 2024.

E2LLM: Encoder Elongated Large Language Models for Long-Context Understanding and Reasoning. Zihan Liao, Jun Wang, Hang Yu, Lingxiao Wei, Jianguo Li, Jun Wang, Wei Zhang. Arxiv 2024.

A Little Goes a Long Way: Efficient Long Context Training and Inference with Partial Contexts. Suyu Ge, Xihui Lin, Yunan Zhang, Jiawei Han, Hao Peng. Arxiv 2024.

How to Train Long-Context Language Models (Effectively). Tianyu Gao, Alexander Wettig, Howard Yen, Danqi Chen. Arxiv 2024.

Breaking the Stage Barrier: A Novel Single-Stage Approach to Long Context Extension for Large Language Models. Haoran Lian, Junmin Chen, Wei Huang, Yizhe Xiong, Wenping Hu, Guiguang Ding, Hui Chen, Jianwei Niu, Zijia Lin, Fuzheng Zhang, Di Zhang. Arxiv 2024.

Adjoint sharding for very long context training of state space models. Xingzi Xu, Amir Tavanaei, Kavosh Asadi, Karim Bouyarmane. Arxiv 2025.

Sliding Window Attention Training for Efficient Large Language Models. Zichuan Fu, Wentao Song, Yejing Wang, Xian Wu, Yefeng Zheng, Yingying Zhang, Derong Xu, Xuetao Wei, Tong Xu, Xiangyu Zhao. Arxiv 2025. ![GitHub Repo stars](https://img.shields.io/github/stars/Lyun0912-wu/LongAttn

ByteScale: Efficient Scaling of LLM Training with a 2048K Context Length on More Than 12,000 GPUs. Hao Ge, Junda Feng, Qi Huang, Fangcheng Fu, Xiaonan Nie, Lei Zuo, Haibin Lin, Bin Cui, Xin Liu. Arxiv 2025.

Token Weighting for Long-Range Language Modeling. Falko Helm, Nico Daheim, Iryna Gurevych. NAACL 2025.

From 128K to 4M: Efficient Training of Ultra-Long Context Large Language Models. Chejian Xu, Wei Ping, Peng Xu, Zihan Liu, Boxin Wang, Mohammad Shoeybi, Bo Li, Bryan Catanzaro. Arxiv 2025.

Arctic Long Sequence Training: Scalable And Efficient Training For Multi-Million Token Sequences. Stas Bekman, Samyam Rajbhandari, Michael Wyatt, Jeff Rasley, Tunji Ruwase, Zhewei Yao, Aurick Qiao, Yuxiong He. Arxiv 2025.

Heterogeneous Parallelism for Multimodal Large Language Model Training. Yashaswi Karnati, Kamran Jafari, Akash Mehra, Li Ding, Pranav Prashant Thombre, Ali Roshan Ghias, Shifang Xu, Parth Mannan, Yu Yao, Hao Wu, Eric Harper, Ashwath Aithal, Nima Tajbakhsh. Arxiv 2026.

Long-Context Fine-Tuning with Limited VRAM. Vladimir Fedosov, Aleksandr Sazhin, Artemiy Grinenko, Frank Woernle. Arxiv 2026.

7.1.2 Long-SFT / Data Synthesis / Alignment

LongLoRA: Efficient Fine-tuning of Long-Context Large Language Models. Yukang Chen, Shengju Qian, Haotian Tang, Xin Lai, Zhijian Liu, Song Han, Jiaya Jia. ICLR 2024 Oral.

Data Engineering for Scaling Language Models to 128K Context. Yao Fu, Rameswar Panda, Xinyao Niu, Xiang Yue, Hannaneh Hajishirzi, Yoon Kim, Hao Peng. Arxiv 2024.

Long Context Alignment with Short Instructions and Synthesized Positions. Wenhao Wu, Yizhong Wang, Yao Fu, Xiang Yue, Dawei Zhu, Sujian Li. Arxiv 2024.

Quest: Query-centric Data Synthesis Approach for Long-context Scaling of Large Language Model. Chaochen Gao, Xing Wu, Qi Fu, Songlin Hu. Arxiv 2024.

ChatQA 2: Bridging the Gap to Proprietary LLMs in Long Context and RAG Capabilities. Peng Xu, Wei Ping, Xianchao Wu, Zihan Liu, Mohammad Shoeybi, Bryan Catanzaro. Arxiv 2024.

Untie the Knots: An Efficient Data Augmentation Strategy for Long-Context Pre-Training in Language Models. Junfeng Tian, Da Zheng, Yang Cheng, Rui Wang, Colin Zhang, Debing Zhang. Arxiv 2024.

Selecting Influential Samples for Long Context Alignment via Homologous Models' Guidance and Contextual Awareness Measurement. Shuzheng Si, Haozhe Zhao, Gang Chen, Yunshui Li, Kangyang Luo, Chuancheng Lv, Kaikai An, Fanchao Qi, Baobao Chang, Maosong Sun. Arxiv 2024.

Large Language Models Can Self-Improve in Long-context Reasoning. Siheng Li, Cheng Yang, Zesen Cheng, Lemao Liu, Mo Yu, Yujiu Yang, Wai Lam. Arxiv 2024.

LeMo: Enabling LEss Token Involvement for MOre Context Fine-tuning. Tuowei Wang, Xingyu Chen, Kun Li, Ting Cao, Ju Ren, Yaoxue Zhang. Arxiv 2025.

NExtLong: Toward Effective Long-Context Training without Long Documents. Chaochen Gao, Xing Wu, Zijia Lin, Debing Zhang, Songlin Hu. Arxiv 2025.

LongReD: Mitigating Short-Text Degradation of Long-Context Large Language Models via Restoration Distillation. Zican Dong, Junyi Li, Jinhao Jiang, Mingyu Xu, Wayne Xin Zhao, Bingning Wang, Weipeng Chen. Arxiv 2025.

LongFaith: Enhancing Long-Context Reasoning in LLMs with Faithful Synthetic Data. Cehao Yang, Xueyuan Lin, Chengjin Xu, Xuhui Jiang, Shengjie Ma, Aofan Liu, Hui Xiong, Jian Guo. Arxiv 2025.

Generalizing From Short to Long: Effective Data Synthesis for Long-Context Instruction Tuning. Wenhao Zhu, Pinzhen Chen, Hanxu Hu, Shujian Huang, Fei Yuan, Jiajun Chen, Alexandra Birch. Arxiv 2025.

LongAttn: Selecting Long-context Training Data via Token-level Attention. Longyun Wu, Dawei Zhu, Guangxiang Zhao, Zhuocheng Yu, Junfeng Ran, Xiangyu Wong, Lin Sun, Sujian Li. Arxiv 2025.

WildLong: Synthesizing Realistic Long-Context Instruction Data at Scale. Jiaxi Li, Xingxing Zhang, Xun Wang, Xiaolong Huang, Li Dong, Liang Wang, Si-Qing Chen, Wei Lu, Furu Wei. Arxiv 2025.

Pause-Tuning for Long-Context Comprehension: A Lightweight Approach to LLM Attention Recalibration. James Begin, Namit Agrawal, Eshan Singh, Yicheng Fu, Sean O'Brien, Vasu Sharma, Kevin Zhu. Arxiv 2025. ![GitHub Repo stars](https://img.shields.io/github/stars/microsoft/LongRoPE

LADM: Long-context Training Data Selection with Attention-based Dependency Measurement for LLMs. Jianghao Chen, Junhong Wu, Yangyifan Xu, Jiajun Zhang. Arxiv 2025.

Scaling Instruction-Tuned LLMs to Million-Token Contexts via Hierarchical Synthetic Data Generation. Linda He, Jue Wang, Maurice Weber, Shang Zhu, Ben Athiwaratkun, Ce Zhang. Arxiv 2025.

Long-Short Alignment for Effective Long-Context Modeling in LLMs. Tianqi Du, Haotian Huang, Yifei Wang, Yisen Wang. Arxiv 2025.

Make Your LLM Fully Utilize the Context. Shengnan An, Zexiong Ma, Zeqi Lin, Nanning Zheng, Jian-Guang Lou. Arxiv 2024.

ACC: Compiling Agent Trajectories for Long-Context Training. Qisheng Su, Zhen Fang, Shiting Huang, Yu Zeng, Yiming Zhao, Kou Shi, Ziao Zhang, Lin Chen, Zehui Chen, Lijun Wu, Feng Zhao. Arxiv 2026.

7.2 Adaptation & RL for Long Context

LongTraceRL: Learning Long-Context Reasoning from Search Agent Trajectories with Rubric Rewards. Nianyi Lin, Jiajie Zhang, Lei Hou, Juanzi Li. Arxiv 2026.

Let's (not) just put things in Context: Test-Time Training for Long-Context LLMs. Rachit Bansal, Aston Zhang, Rishabh Tiwari, Lovish Madaan, Sai Surya Duvvuri, Devvrit Khatri, David Brandfonbrener, David Alvarez-Melis, Prajjwal Bhargava, Mihir Sanjay Kale, Samy Jelassi. Arxiv 2025.

In-Place Test-Time Training (In-Place TTT). Guhao Feng, Shengjie Luo, Kai Hua, Ge Zhang, Di He, Wenhao Huang, Tianle Cai. ICLR 2026 Oral.

With Greater Text Comes Greater Necessity: Inference-Time Training Helps Long Text Generation. Y. Wang, D. Ma, D. Cai. Arxiv 2024.

LOGO -- Long cOntext aliGnment via efficient preference Optimization. Zecheng Tang, Zechen Sun, Juntao Li, Qiaoming Zhu, Min Zhang. [ICML 2025].

LongReward: Improving Long-context Large Language Models with AI Feedback. Jiajie Zhang, Zhongni Hou, Xin Lv, Shulin Cao, Zhenyu Hou, Yilin Niu, Lei Hou, Yuxiao Dong, Ling Feng, Juanzi Li. Arxiv 2024.

LongPO: Long Context Self-Evolution of Large Language Models through Short-to-Long Preference Optimization. Guanzheng Chen, Xin Li, Michael Qizhe Shieh, Lidong Bing. Arxiv 2025.

End-to-End Test-Time Training for Long Context. Arnuv Tandon, Karan Dalal, Xinhao Li, Daniel Koceja, Marcel Rød, Sam Buchanan, Xiaolong Wang, Jure Leskovec, Sanmi Koyejo, Tatsunori Hashimoto, Carlos Guestrin, Jed McCaleb, Yejin Choi, Yu Sun. Arxiv 2025.

UIO-LLMs: Unbiased Incremental Optimization for Long-Context LLMs. Wenhao Li, Mingbao Lin, Yunshan Zhong, Shuicheng Yan, Rongrong Ji. Arxiv 2024.

LongStraw: Long-Context RL Beyond 2M Tokens under a Fixed GPU Budget. Changhai Zhou, Kieran Liu, Yuhua Zhou, Qian Qiao, Jun Gao, Harry Zhang, Irvine Lu, Nolan Ho, Lucian Li, Andrew Lei, Cleon Cheng, Steven Chiang, Yihang Zeng, Di Zhang, Rio Yang, Kaijie Chen, Andrew Chen, Pony Ma, Weizhong Zhang, Cheng Jin. Arxiv 2026.

Beyond Reward Engineering: A Data Recipe for Long-Context Reinforcement Learning. Xiaoyue Xu, Sikui Zhang, Xiaorong Wang, Xu Han, Chaojun Xiao. Arxiv 2026.

8. Long-Term Memory
8.1 Dialogue & Persona Memory

MemoryBank: Enhancing Large Language Models with Long-Term Memory. Wanjun Zhong, Lianghong Guo, Qiqi Gao, He Ye, Yanlin Wang. Arxiv 2023.

Recursively Summarizing Enables Long-Term Dialogue Memory in Large Language Models. Qingyue Wang, Liang Ding, Yanan Cao, Zhiliang Tian, Shi Wang, Dacheng Tao, Li Guo. Arxiv 2023.

Evolving Large Language Model Assistant with Long-Term Conditional Memory. Ruifeng Yuan, Shichao Sun, Zili Wang, Ziqiang Cao, Wenjie Li. Arxiv 2024.

Commonsense-augmented Memory Construction and Management in Long-term Conversations via Context-aware Persona Refinement. Hana Kim, Kai Tzu-iunn Ong, Seoyeon Kim, Dongha Lee, Jinyoung Yeo. Arxiv 2024.

Steering Conversational Large Language Models for Long Emotional Support Conversations. Navid Madani, Sougata Saha, Rohini Srihari. Arxiv 2024.

SPAR: Personalized Content-Based Recommendation via Long Engagement Attention. Chiyu Zhang, Yifei Sun, Jun Chen, Jie Lei, Muhammad Abdul-Mageed, Sinong Wang, Rong Jin, Sem Park, Ning Yao, Bo Long. Arxiv 2024.

Compress to Impress: Unleashing the Potential of Compressive Memory in Real-World Long-Term Conversations. Nuo Chen, Hongguang Li, Juhua Huang, Baoyuan Wang, Jia Li. Arxiv 2024.

StreamingDialogue: Prolonged Dialogue Learning via Long Context Compression with Minimal Losses. Jia-Nan Li, Quan Tu, Cunli Mao, Zhengtao Yu, Ji-Rong Wen, Rui Yan. Arxiv 2024.

Toward Conversational Agents with Context and Time Sensitive Long-term Memory. Nick Alonso, Tomás Figliolia, Anthony Ndirango, Beren Millidge. Arxiv 2024.

Position Debiasing Fine-Tuning for Causal Perception in Long-Term Dialogue. Shixuan Fan, Wei Wei, Wendi Li, Xian-Ling Mao, Wenfeng Xie, Dangyang Chen. Arxiv 2024.

CarMem: Enhancing Long-Term Memory in LLM Voice Assistants through Category-Bounding. Johannes Kirmayr, Lukas Stappen, Phillip Schneider, Florian Matthes, Elisabeth André. COLING 2025.

A Heterogeneous Temporal Memory Governance Framework for Long-Term LLM Persona Consistency. Zhao Yang, Wang Huan, Li Yingshuo, Tu Haomiao, Lin Hujite. Arxiv 2026.

Improving Multi-turn Dialogue Consistency with Self-Recall Thinking. Renning Pang, Tian Lan, Leyuan Liu, Xiaoming Huang, Piao Tong, Xiaosong Zhang. Arxiv 2026.

8.2 Parametric, Augmented & Hierarchical Memory

Unleashing Infinite-Length Input Capacity for Large-scale Language Models with Self-Controlled Memory System. Xinnian Liang, Bing Wang, Hui Huang, Shuangzhi Wu, Peihao Wu, Lu Lu, Zejun Ma, Zhoujun Li. Arxiv 2023.

Improve Long-term Memory Learning Through Rescaling the Error Temporally. Shida Wang, Zhanglu Yan. Arxiv 2023.

HMT: Hierarchical Memory Transformer for Long Context Language Processing. Zifan He, Zongyue Qin, Neha Prakriya, Yizhou Sun, Jason Cong. Arxiv 2024.

SirLLM: Streaming Infinite Retentive LLM. Yao Yao, Zuchao Li, Hai Zhao. Arxiv 2024.

M+: Extending MemoryLLM with Scalable Long-Term Memory. Yu Wang, Dmitry Krotov, Yuanzhe Hu, Yifan Gao, Wangchunshu Zhou, Julian McAuley, Dan Gutfreund, Rogerio Feris, Zexue He. Arxiv 2025.

LM2: Large Memory Models. Jikun Kang, Wenqi Wu, Filippos Christianos, Alex J. Chan, Fraser Greenlee, George Thomas, Marvin Purtorab, Andy Toulis. Arxiv 2025.
       

MEMORYLLM: Towards Self-Updatable Large Language Models. Yu Wang, Yifan Gao, Xiusi Chen, Haoming Jiang, Shiyang Li, Jingfeng Yang, Qingyu Yin, Zheng Li, Xian Li, Bing Yin, Jingbo Shang, Julian McAuley. ICML 2024.

EpMAN: Episodic Memory AttentioN for Generalizing to Longer Contexts. Subhajit Chaudhury, Payel Das, Sarathkrishna Swaminathan, Georgios Kollias, Elliot Nelson, Khushbu Pahwa, Tejaswini Pedapati, Igor Melnyk, Matthew Riemer. Arxiv 2025.

Cognitive Memory in Large Language Models. Lianlei Shan, Shixian Luo, Zezhou Zhu, Yu Yuan, Yong Wu. Arxiv 2025.

Fast-weight Product Key Memory. Tianyu Zhao, Llion Jones. Arxiv 2026.

δ-mem: Efficient Online Memory for Large Language Models. Jingdi Lei, Di Zhang, Junxian Li, Weida Wang, Kaixuan Fan, Xiang Liu, Qihan Liu, Xiaoteng Ma, Baian Chen, Soujanya Poria. Arxiv 2026.

A Human-Inspired Reading Agent with Gist Memory of Very Long Contexts. Kuang-Huei Lee, Xinyun Chen, Hiroki Furuta, John Canny, Ian Fischer. Arxiv 2024.

Towards LifeSpan Cognitive Systems. Yu Wang, Chi Han, Tongtong Wu, Xiaoxin He, Wangchunshu Zhou, Nafis Sadeq, Xiusi Chen, Zexue He, Wei Wang, Gholamreza Haffari, Heng Ji, Julian McAuley. TMLR 2024.

Can Memory-Augmented Language Models Generalize on Reasoning-in-a-Haystack Tasks?. Payel Das, Ching-Yun Ko, Sihui Dai, Georgios Kollias, Subhajit Chaudhury, Aurelie Lozano. Arxiv 2025.

Human-Like Lifelong Memory: A Neuroscience-Grounded Architecture for Infinite Interaction. Diego C. Lerma-Torres. Arxiv 2026.

Human-like Episodic Memory for Infinite Context LLMs. Zafeirios Fountas, Martin A Benfeghoul, Adnan Oomerjee, Fenia Christopoulou, Gerasimos Lampouras, Haitham Bou-Ammar, Jun Wang. Arxiv 2024.

EvoEmbedding: Evolvable Representations for Long-Context Retrieval and Agentic Memory. Chang Nie, Chaoyou Fu, Junlan Feng, Caifeng Shan. Arxiv 2026.

8.3 Agentic & Working Memory

Empowering Working Memory for Large Language Model Agents. Jing Guo, Nan Li, Jianchuan Qi, Hang Yang, Ruiqiao Li, Yuzhen Feng, Si Zhang, Ming Xu. Arxiv 2024.

HiAgent: Hierarchical Working Memory Management for Solving Long-Horizon Agent Tasks with Large Language Model. Mengkang Hu, Tianxing Chen, Qiguang Chen, Yao Mu, Wenqi Shao, Ping Luo. Arxiv 2024.

Position: Episodic Memory is the Missing Piece for Long-Term LLM Agents. Mathis Pink, Qinyuan Wu, Vy Ai Vo, Javier Turek, Jianing Mu, Alexander Huth, Mariya Toneva. Arxiv 2025.

MemAgent: Reshaping Long-Context LLM with Multi-Conv RL-based Memory Agent. Hongli Yu, Tinghong Chen, Jiangtao Feng, Jiangjie Chen, Weinan Dai, Qiying Yu, Ya-Qin Zhang, Wei-Ying Ma, Jingjing Liu, Mingxuan Wang, Hao Zhou. Arxiv 2025.

Explore with Long-term Memory: A Benchmark and Multimodal LLM-based Reinforcement Learning Framework for Embodied Exploration. Sen Wang, Bangwei Liu, Zhenkun Gao, Lizhuang Ma, Xuhong Wang, Yuan Xie, Xin Tan. Arxiv 2026.

Omni-SimpleMem: Autoresearch-Guided Discovery of Lifelong Multimodal Agent Memory. Jiaqi Liu, Zipeng Ling, Shi Qiu, Yanqing Liu, Siwei Han, Peng Xia, Haoqin Tu, Zeyu Zheng, Cihang Xie, Charles Fleming, Mingyu Ding, Huaxiu Yao. Arxiv 2026.

Cognifold: Always-On Proactive Memory via Cognitive Folding. Suli Wang, Yiqun Duan, Yu Deng, Rundong Zhao, Dai Shi, Xinliang Zhou. Arxiv 2026.

SAGE: A Novelty Gate for Efficient Memory Evolution in Agentic LLMs. Sijia Wang, Dhanajit Brahma, Ricardo Henao. Arxiv 2026.

ExpGraph: Model-Agnostic Experience Learning with Graph-Structured Memory for LLM Agents. Tao Feng, Chongrui Ye, Tianyang Luo, Jingjun Xu, Xueqiang Xu, Haozhen Zhang, Zhigang Hua, Yan Xie, Shuang Yang, Ge Liu, Jiaxuan You. Arxiv 2026.

Learning What to Remember: A Cognitively Grounded Multi-Factor Value Model for Agentic Memory. Zhibao Chen, Qian Cheng. Arxiv 2026.

Agentic Context Management: Solving Agent Memory and Cost by Treating Them as Lifecycle and Architecture Problems. Gaurav Dadhich. Arxiv 2026.

MemTools: A Unified Research Framework for Interoperable Agent Memory. Chengfeng Zhao, Jinhui Chen, Sirui Liang, Shizhu He, Yequan Wang, Jun Zhao, Kang Liu. Arxiv 2026.

Delivery, Not Storage: Cue-Anchored Working Memory as a Harness Property for Coding Agents. Swapnanil Saha. Arxiv 2026.

PRO-LONG: Programmatic Memory Enables Long-Horizon Reasoning. Alexis Fox, Junlin Wang, Paul Rosu, Bhuwan Dhingra. Arxiv 2026.

Remember When It Matters: Proactive Memory Agent for Long-Horizon Agents. Yifan Wu, Lizhu Zhang, Yuhang Zhou, Mingyi Wang, Bo Peng, Serena Li, Xiangjun Fan, Zhuokai Zhao. Arxiv 2026.

SelfMem: Self-Optimizing Memory for AI Agents. Shu Yang, Junchao Wu, Derek F. Wong, Di Wang. Arxiv 2026.

MemReread: Enhancing Agentic Long-Context Reasoning via Memory-Guided Rereading. Baibei Ji, Xiaoyang Weng, Juntao Li, Zecheng Tang, Yihang Lou, Min Zhang. Arxiv 2026.

Oracle Agent Memory as an Enterprise Memory Substrate for Long-Horizon AI Agents. Richmond Alake, Cesare Bernardis, Paul Cayet, Luca Engel, Damien Hilloulin, Sungpack Hong, Allen Hosler, Nickolas Kavantzas, Ingo Kossyk, Son Le, Rhicheek Patra, Kartik Talamadupula, Valentin Venzin. Arxiv 2026.

LightMem-Ego: Your AI Memory for Everyday Life. Yijun Chen, Boyi Xiao, Yixian Zhao, Haoting Xia, Buqiang Xu, Jizhan Fang, Yanya Li, Yaqi Zheng, Xuehai Wang, Zirui Xue, Liuxin Zhang, Hui Li, Ningyu Zhang. Arxiv 2026.

AttriMem: Attribution-Guided Process Feedback for Agent Memory Learning. Qinfeng Li, Yuntai Bao, Xinyan Yu, Hongze Chen, Wenqi Zhang, Xuhong Zhang. Arxiv 2026.

From Memory to Skills: Evidence-Grounded Co-Evolution Governance for Long-Horizon LLM Agents. Bo Tang, Yang Zhang, Guomian Zhuang, Wenqiang Wei, Gaoyang Zheng, Lindong Xie, Yanchao Tan, Feiyu Xiong, Qingyu Yang, Edward Chung, Zhiyu li. Arxiv 2026.

MemTrain: Self-Supervised Context Memory Training. Ziheng Li, Xingrun Xing, Haoqing Wang, Zhi-Hong Deng, Yehui Tang. Arxiv 2026.

SAM: State-Adaptive Memory for Long-Horizon Reasoning Agent. Yuyang Hu, Hongjin Qian, Shuting Wang, Jiongnan Liu, Ziliang Zhao, Jiejun Tan, Zheng Liu, Zhicheng Dou. Arxiv 2026.

Mem-$π$: Adaptive Memory through Learning When and What to Generate. Xiaoqiang Wang, Chao Wang, Hadi Nekoei, Christopher Pal, Alexandre Lacoste, Spandana Gella, Bang Liu, Perouz Taslakian. Arxiv 2026.

Personalize-then-Store: Benchmarking and Learning Personalized Memory for Long-horizon Agents. Yeonjun In, Wonjoong Kim, Sangwu Park, Kanghoon Yoon, Chanyoung Park. Arxiv 2026.

StructMem: Structured Memory for Long-Horizon Behavior in LLMs. Buqiang Xu, Yijun Chen, Jizhan Fang, Ruobin Zhong, Yunzhi Yao, Yuqi Zhu, Lun Du, Shumin Deng. Arxiv 2026.

Memanto: Typed Semantic Memory with Information-Theoretic Retrieval for Long-Horizon Agents. Seyed Moein Abtahi, Rasa Rahnema, Hetkumar Patel, Neel Patel, Majid Fekri, Tara Khani. Arxiv 2026.

9. Retrieval-Augmented Generation
9.1 Long-Document QA & Iterative Reasoning RAG

Retrieval Meets Reasoning: Dynamic In-Context Editing for Long-Text Understanding. Weizhi Fei, Xueyan Niu, Guoqing Xie, Yanhua Zhang, Bo Bai, Lei Deng, Wei Han. Arxiv 2024.

FoRAG: Factuality-optimized Retrieval Augmented Generation for Web-enhanced Long-form Question Answering. Tianchi Cai, Zhiwen Tan, Xierui Song, Tao Sun, Jiyan Jiang, Yunqi Xu, Yinger Zhang, Jinjie Gu. Arxiv 2024.

Retrieve, Summarize, Plan: Advancing Multi-hop Question Answering with an Iterative Approach. Zhouyu Jiang, Mengshu Sun, Lei Liang, Zhiqiang Zhang. Arxiv 2024.

Making Long-Context Language Models Better Multi-Hop Reasoners. Yanyang Li, Shuo Liang, Michael R. Lyu, Liwei Wang. ACL 2024.

Writing in the Margins: Better Inference Pattern for Long Context Retrieval. Melisa Russak, Umar Jamil, Christopher Bryant, Kiran Kamble, Axel Magnuson, Mateusz Russak, Waseem AlShikh. Arxiv 2024.

Bridging Context Gaps: Leveraging Coreference Resolution for Long Contextual Understanding. Yanming Liu, Xinyue Peng, Jiannan Cao, Shi Bo, Yanxin Shen, Xuhong Zhang, Sheng Cheng, Xun Wang, Jianwei Yin, Tianyu Du. Arxiv 2024.

ALR2: A Retrieve-then-Reason Framework for Long-context Question Answering. Huayang Li, Pat Verga, Priyanka Sen, Bowen Yang, Vijay Viswanathan, Patrick Lewis, Taro Watanabe, Yixuan Su. Arxiv 2024.

GARLIC: LLM-Guided Dynamic Progress Control with Hierarchical Weighted Graph for Long Document QA. Xinyu Wang, Yanzheng Xiang, Lin Gui, Yulan He. Arxiv 2024.

Enhancing Long Context Performance in LLMs Through Inner Loop Query Mechanism. Yimin Tang, Yurong Xu, Ning Yan, Masood Mortazavi. NeurIPS 2024.

LongRAG: A Dual-Perspective Retrieval-Augmented Generation Paradigm for Long-Context Question Answering. Qingfei Zhao, Ruobing Wang, Yukuo Cen, Daren Zha, Shicheng Tan, Yuxiao Dong, Jie Tang. Arxiv 2024.

Eliciting In-context Retrieval and Reasoning for Long-context Large Language Models. Yifu Qiu, Varun Embar, Yizhe Zhang, Navdeep Jaitly, Shay B. Cohen, Benjamin Han. Arxiv 2024.

MuDAF: Long-Context Multi-Document Attention Focusing through Contrastive Learning on Attention Heads. Weihao Liu, Ning Wu, Shiping Yang, Wenbiao Ding, Shining Liang, Ming Gong, Dongmei Zhang. Arxiv 2025.

ReaRAG: Knowledge-guided Reasoning Enhances Factuality of Large Reasoning Models with Iterative Retrieval Augmented Generation. Zhicheng Lee, Shulin Cao, Jinxin Liu, Jiajie Zhang, Weichuan Liu, Xiaoyin Che, Lei Hou, Juanzi Li. Arxiv 2025.

FReM: A Flexible Reasoning Mechanism for Balancing Quick and Slow Thinking in Long-Context Question Answering. Zhengyi Zhao, Shubo Zhang, Zezhong Wang, Bin Liang, Binyang Li, Kam-Fai Wong. Arxiv 2025.

Dynamic Chunking and Selection for Reading Comprehension of Ultra-Long Context in Large Language Models. Boheng Sheng, Jiacheng Yao, Meicong Zhang, Guoxiu He. Arxiv 2025.

Imagination Augmented Generation: Learning to Imagine Richer Context for Question Answering over Large Language Models. Huanxuan Liao, Shizhu He, Yao Xu, Yuanzhe Zhang, Kang Liu, Shengping Liu, Jun Zhao. Arxiv 2024.

SEGMENT+: Long Text Processing with Short-Context Language Models. Wei Shi, Shuang Li, Kerun Yu, Jinglei Chen, Zujie Liang, Xinhui Wu, Yuxi Qian, Feng Wei, Bo Zheng, Jiaqing Liang, Jiangjie Chen, Yanghua Xiao. Arxiv 2024.

LLM×MapReduce: Simplified Long-Sequence Processing using Large Language Models. Zihan Zhou, Chong Li, Xinyi Chen, Shuo Wang, Yu Chao, Zhili Li, Haoyu Wang, Rongqiao An, Qi Shi, Zhixing Tan, Xu Han, Xiaodong Shi, Zhiyuan Liu, Maosong Sun. Arxiv 2024.

9.2 Long-Context vs RAG: Comparison & Hybrid

Walking Down the Memory Maze: Beyond Context Limit through Interactive Reading. Howard Chen, Ramakanth Pasunuru, Jason Weston, Asli Celikyilmaz. Arxiv 2023.

Retrieval Head Mechanistically Explains Long-Context Factuality. Wenhao Wu, Yizhong Wang, Guangxuan Xiao, Hao Peng, Yao Fu. Arxiv 2024.

Are Long-LLMs A Necessity For Long-Context Tasks?. Hongjin Qian, Zheng Liu, Peitian Zhang, Kelong Mao, Yujia Zhou, Xu Chen, Zhicheng Dou. Arxiv 2024.

LongRAG: Enhancing Retrieval-Augmented Generation with Long-context LLMs. Ziyan Jiang, Xueguang Ma, Wenhu Chen. Arxiv 2024.
       

In Defense of RAG in the Era of Long-Context Language Models. Tan Yu, Anbang Xu, Rama Akkiraju. Arxiv 2024.

Inference Scaling for Long-Context Retrieval Augmented Generation. Zhenrui Yue, Honglei Zhuang, Aijun Bai, Kai Hui, Rolf Jagerman, Hansi Zeng, Zhen Qin, Dong Wang, Xuanhui Wang, Michael Bendersky. Arxiv 2024.

Long-Context LLMs Meet RAG: Overcoming Challenges for Long Inputs in RAG. Bowen Jin, Jinsung Yoon, Jiawei Han, Sercan O. Arik. Arxiv 2024.

9.3 Memory-Augmented RAG

KG-RAG: Bridging the Gap Between Knowledge and Creativity. Diego Sanmartin. Arxiv 2024.

HippoRAG: Neurobiologically Inspired Long-Term Memory for Large Language Models. Bernal Jiménez Gutiérrez, Yiheng Shu, Yu Gu, Michihiro Yasunaga, Yu Su. Arxiv 2024.

FragRel: Exploiting Fragment-level Relations in the External Memory of Large Language Models. Xihang Yue, Linchao Zhu, Yi Yang. Arxiv 2024.

Memory3: Language Modeling with Explicit Memory. Hongkang Yang, Zehao Lin, Wenjin Wang, Hao Wu, Zhiyu Li, Bo Tang, Wenqiang Wei, Jinbo Wang, Zeyun Tang, Shichao Song, Chenyang Xi, Yu Yu, Kai Chen, Feiyu Xiong, Linpeng Tang, Weinan E. Arxiv 2024.

MemLong: Memory-Augmented Retrieval for Long Text Modeling. Weijie Liu, Zecheng Tang, Juntao Li, Kehai Chen, Min Zhang. Arxiv 2024.

MemoRAG: Moving towards Next-Gen RAG Via Memory-Inspired Knowledge Discovery. Hongjin Qian, Peitian Zhang, Zheng Liu, Kelong Mao, Zhicheng Dou. Arxiv 2024.

Graph of Records: Boosting Retrieval Augmented Generation for Long-context Summarization with Graphs. Haozhen Zhang, Tao Feng, Jiaxuan You. Arxiv 2024.

Long Context Modeling with Ranked Memory-Augmented Retrieval. Ghadir Alselwi, Hao Xue, Shoaib Jameel, Basem Suleiman, Flora D. Salim, Imran Razzak. Arxiv 2025.

Tuning LLMs by RAG Principles: Towards LLM-native Memory. Jiale Wei, Shuchi Wu, Ruochen Liu, Xiang Ying, Jingbo Shang, Fangbo Tao. Arxiv 2025.

Enhancing Long-Term Memory using Hierarchical Aggregate Tree for Retrieval Augmented Generation. Aadharsh Aadhithya A, Sachin Kumar S, Soman K.P. Arxiv 2024.

Thinking Ahead: Prospection-Guided Retrieval of Memory with Language Models. Harshita Chopra, Krishna Kant Chintalapudi, Suman Nath, Ryen W. White, Chirag Shah. Arxiv 2026.

Why Neighborhoods Matter: Traversal Context and Provenance in Agentic GraphRAG. Riccardo Terrenzi, Maximilian von Zastrow, Serkan Ayvaz. Arxiv 2026.

9.4 RAG Pipelines: Chunk Caches & KV Reuse

Attendre: Wait To Attend By Retrieval With Evicted Queries in Memory-Based Transformers for Long Context Processing. Zi Yang, Nan Hua. Arxiv 2024.

TurboRAG: Accelerating Retrieval-Augmented Generation with Precomputed KV Caches for Chunked Text. Songshuo Lu, Hua Wang, Yutian Rong, Zhi Chen, Yaohua Tang. Arxiv 2024.

CacheFocus: Dynamic Cache Re-Positioning for Efficient Retrieval-Augmented Generation. Kun-Hui Lee, Eunhwan Park, Donghoon Han, Seung-Hoon Na. Arxiv 2025.

Cache-Craft: Managing Chunk-Caches for Efficient Retrieval-Augmented Generation. Shubham Agarwal, Sai Sundaresan, Subrata Mitra, Debabrata Mahapatra, Archit Gupta, Rounak Sharma, Nirmal Joshua Kapu, Tong Yu, Shiv Saini. SIGMOD 2025.

Cartridges at Scale: Training Modular KV Caches over Large Document Collections. Momchil Hardalov, Gonzalo Iglesias, Adrià de Gispert. Arxiv 2026.

LazyAttention: Efficient Retrieval-Augmented Generation with Deferred Positional Encoding. Haocheng Xia, Mihir Pamnani, Hanxi Fang, Supawit Chockchowwat, Yongjoo Park. ICML 2026.

Can I Buy Your KV Cache? Luoyuan Zhang. Arxiv 2026.

9.5 Retriever, Indexing & RAG Optimization

BGE Landmark Embedding: A Chunking-Free Embedding Method For Retrieval Augmented Long-Context Large Language Models. Kun Luo, Zheng Liu, Shitao Xiao, Kang Liu. Arxiv 2024.

Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity. Soyeong Jeong, Jinheon Baek, Sukmin Cho, Sung Ju Hwang, Jong C. Park. Arxiv 2024.

RQ-RAG: Learning to Refine Queries for Retrieval Augmented Generation. Chi-Min Chan, Chunpu Xu, Ruibin Yuan, Hongyin Luo, Wei Xue, Yike Guo, Jie Fu. Arxiv 2024.

Improving Retrieval Augmented Open-Domain Question-Answering with Vectorized Contexts. Zhuo Chen, Xinyu Wang, Yong Jiang, Pengjun Xie, Fei Huang, Kewei Tu. Arxiv 2024.

Superposition Prompting: Improving and Accelerating Retrieval-Augmented Generation. Thomas Merth, Qichen Fu, Mohammad Rastegari, Mahyar Najibi. Arxiv 2024.

Multi-view Content-aware Indexing for Long Document Retrieval. Kuicai Dong, Derrick Goh Xin Deik, Yi Quan Lee, Hao Zhang, Xiangyang Li, Cong Zhang, Yong Liu. Arxiv 2024.

FlashBack:Efficient Retrieval-Augmented Language Modeling for Long Context Inference. Runheng Liu, Xingchen Xiao, Heyan Huang, Zewen Chi, Zhijing Wu. Arxiv 2024.

Accelerating Inference of Retrieval-Augmented Generation via Sparse Context Selection. Yun Zhu, Jia-Chen Gu, Caitlin Sikora, Ho Ko, Yinxiao Liu, Chu-Cheng Lin, Lei Shu, Liangchen Luo, Lei Meng, Bang Liu, Jindong Chen. Arxiv 2024.

Multi-Head RAG: Solving Multi-Aspect Problems with LLMs. Maciej Besta, Ales Kubicek, Roman Niggli, Robert Gerstenberger, Lucas Weitzendorf, Mingyuan Chi, Patrick Iff, Joanna Gajda, Piotr Nyczyk, Jürgen Müller, Hubert Niewiadomski, Marcin Chrapek, Michał Podstawski, Torsten Hoefler. Arxiv 2024.

From Artificial Needles to Real Haystacks: Improving Retrieval Capabilities in LLMs by Finetuning on Synthetic Data. Zheyang Xiong, Vasilis Papageorgiou, Kangwook Lee, Dimitris Papailiopoulos. Arxiv 2024.

Speculative RAG: Enhancing Retrieval Augmented Generation through Drafting. Zilong Wang, Zifeng Wang, Long Le, Huaixiu Steven Zheng, Swaroop Mishra, Vincent Perot, Yuwei Zhang, Anush Mattapalli, Ankur Taly, Jingbo Shang, Chen-Yu Lee, Tomas Pfister. Arxiv 2024.

R^2AG: Incorporating Retrieval Information into Retrieval Augmented Generation. Fuda Ye, Shuangyin Li, Yongqi Zhang, Lei Chen. Arxiv 2024.

You Only Use Reactive Attention Slice For Long Context Retrieval. Yun Joon Soh, Hanxian Huang, Yuandong Tian, Jishen Zhao. Arxiv 2024.

SMART-RAG: Selection using Determinantal Matrices for Augmented Retrieval. Jiatao Li, Xinyu Hu, Xiaojun Wan. Arxiv 2024.

Lighter And Better: Towards Flexible Context Adaptation For Retrieval Augmented Generation. Zheng Liu, Chenyuan Wu, Ninglu Shao, Shitao Xiao, Chaozhuo Li, Defu Lian. CIKM 2024.

Astute RAG: Overcoming Imperfect Retrieval Augmentation and Knowledge Conflicts for Large Language Models. Fei Wang, Xingchen Wan, Ruoxi Sun, Jiefeng Chen, Sercan Ö. Arık. Arxiv 2024.

ChuLo: Chunk-Level Key Information Representation for Long Document Processing. Yan Li, Caren Han, Yue Dai, Feiqi Cao. Arxiv 2024.

Reducing Distraction in Long-Context Language Models by Focused Learning. Zijun Wu, Bingyuan Liu, Ran Yan, Lei Chen, Thomas Delteil. Arxiv 2024.

Sliding Windows Are Not the End: Exploring Full Ranking with Long-Context Large Language Models. Wenhan Liu, Xinyu Ma, Yutao Zhu, Ziliang Zhao, Shuaiqiang Wang, Dawei Yin, Zhicheng Dou. Arxiv 2024.

OkraLong: A Flexible Retrieval-Augmented Framework for Long-Text Query Processing. Yulong Hui, Yihao Liu, Yao Lu, Huanchen Zhang. Arxiv 2025.

Focus Directions Make Your Language Models Pay More Attention to Relevant Contexts. Youxiang Zhu, Ruochen Li, Danqing Wang, Daniel Haehn, Xiaohui Liang. Arxiv 2025.

Conflict-Aware Soft Prompting for Retrieval-Augmented Generation. Eunseong Choi, June Park, Hyeri Lee, Jongwuk Lee. EMNLP 2025.

Infini-gram: Scaling Unbounded n-gram Language Models to a Trillion Tokens. Jiacheng Liu, Sewon Min, Luke Zettlemoyer, Yejin Choi, Hannaneh Hajishirzi. Arxiv 2024.

PEAR: Position-Embedding-Agnostic Attention Re-weighting Enhances Retrieval-Augmented Generation with Zero Inference Overhead. Tao Tan, Yining Qian, Ang Lv, Hongzhan Lin, Songhao Wu, Yongbo Wang, Feng Wang, Jingtong Wu, Xin Lu, Rui Yan. Arxiv 2024.

Efficient Long-range Language Modeling with Self-supervised Causal Retrieval. Xiang Hu, Zhihao Teng, Wei Wu, Kewei Tu. Arxiv 2024.

Hierarchical Document Refinement for Long-context Retrieval-augmented Generation. Jiajie Jin, Xiaoxi Li, Guanting Dong, Yuyao Zhang, Yutao Zhu, Yongkang Wu, Zhonghua Li, Qi Ye, Zhicheng Dou. Arxiv 2025.

Is Grep All You Need? How Agent Harnesses Reshape Agentic Search. Sahil Sen, Akhil Kasturi, Elias Lumer, Anmol Gulati, Vamse Kumar Subbiah. Arxiv 2026.

Stop Overthinking: Unlocking Efficient Listwise Reranking with Minimal Reasoning. Danyang Liu, Kan Li. Arxiv 2026.

9.6 RAG Surveys & Evaluation

A Survey on RAG Meets LLMs: Towards Retrieval-Augmented Large Language Models. Yujuan Ding, Wenqi Fan, Liangbo Ning, Shijie Wang, Hengyun Li, Dawei Yin, Tat-Seng Chua, Qing Li. Arxiv 2024.

Evaluation of Retrieval-Augmented Generation: A Survey. Hao Yu, Aoran Gan, Kai Zhang, Shiwei Tong, Qi Liu, Zhaofeng Liu. Arxiv 2024.

Contextual Compression in Retrieval-Augmented Generation for Large Language Models: A Survey. Sourav Verma. Arxiv 2024.

Retrieval Augmented Generation (RAG) and Beyond: A Comprehensive Survey on How to Make your LLMs use External Data More Wisely. Siyun Zhao, Yuqing Yang, Zilong Wang, Zhiyuan He, Luna K. Qiu, Lili Qiu. Arxiv 2024.

A Survey on Knowledge-Oriented Retrieval-Augmented Generation. Mingyue Cheng, Yucong Luo, Jie Ouyang, Qi Liu, Huijie Liu, Li Li, Shuo Yu, Bohou Zhang, Jiawei Cao, Jie Ma, Daoyu Wang. Arxiv 2025.

RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation. Dongyu Ru, Lin Qiu, Xiangkun Hu, Tianhang Zhang, Peng Shi, Shuaichen Chang, Cheng Jiayang, Cunxiang Wang, Shichao Sun, Huanyu Li, Zizhao Zhang, Binjie Wang, Jiarong Jiang, Tong He, Zhiguo Wang, Pengfei Liu, Yue Zhang, Zheng Zhang. Arxiv 2024.

Why Retrieval-Augmented Generation Fails: A Graph Perspective. Kai Guo, Xinnan Dai, Zhibo Zhang, Nuohan Lin, Shenglai Zeng, Jie Ren, Haoyu Han, Jiliang Tang. Arxiv 2026.

10. In-Context Learning (Many-shot / Long-ICL)

Feature-Adaptive and Data-Scalable In-Context Learning. Jiahao Li, Quan Wang, Licheng Zhang, Guoqing Jin, Zhendong Mao. Arxiv 2024.

Implicit In-context Learning. Zhuowei Li, Zihao Xu, Ligong Han, Yunhe Gao, Song Wen, Di Liu, Hao Wang, Dimitris N. Metaxas. Arxiv 2024.

Is In-Context Learning Sufficient for Instruction Following in LLMs?. Hao Zhao, Maksym Andriushchenko, Francesco Croce, Nicolas Flammarion. Arxiv 2024.

Demonstration Notebook: Finding the Most Suited In-Context Learning Example from Interactions. Yiming Tang, Bin Dong. Arxiv 2024.

Multimodal Task Vectors Enable Many-Shot Multimodal In-Context Learning. Brandon Huang, Chancharik Mitra, Assaf Arbelle, Leonid Karlinsky, Trevor Darrell, Roei Herzig. Arxiv 2024.

Revisiting In-Context Learning with Long Context Language Models. Jinheon Baek, Sun Jae Lee, Prakhar Gupta, Geunseob (GS)Oh, Siddharth Dalmia, Prateek Kolhar. Arxiv 2024.

Lost in the Passage: Passage-level In-context Learning Does Not Necessarily Need a "Passage". Hao Sun, Chenming Tang, Gengyang Li, Yunfang Wu. Arxiv 2025.

Efficient Many-Shot In-Context Learning with Dynamic Block-Sparse Attention. Emily Xiao, Chin-Jou Li, Yilin Zhang, Graham Neubig, Amanda Bertsch. Arxiv 2025.

Large Language Models Know What Makes Exemplary Contexts. Quanyu Long, Jianda Chen, Wenya Wang, Sinno Jialin Pan. Arxiv 2024.

Can Few-shot Work in Long-Context? Recycling the Context to Generate Demonstrations. Arie Cattan, Alon Jacovi, Alex Fabrikant, Jonathan Herzig, Roee Aharoni, Hannah Rashkin, Dror Marcus, Avinatan Hassidim, Yossi Matias, Idan Szpektor, Avi Caciularu. Arxiv 2024.

InfiniteICL: Breaking the Limit of Context Window Size via Long Short-term Memory Transformation. Bowen Cao, Deng Cai, Wai Lam. Arxiv 2025.

In-Context Learning State Vector with Inner and Momentum Optimization. Dongfang Li, Zhenyu Liu, Xinshuo Hu, Zetian Sun, Baotian Hu, Min Zhang. Arxiv 2024.

11. Context Compression
11.1 Token / Prompt Compression
11.1.1 Hard Prompt & Token Pruning

Compressing Context to Enhance Inference Efficiency of Large Language Models. Yucheng Li, Bo Dong, Chenghua Lin, Frank Guerin. Arxiv 2023.

LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models. Huiqiang Jiang, Qianhui Wu, Chin-Yew Lin, Yuqing Yang, Lili Qiu. Arxiv 2023.

LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression. Huiqiang Jiang, Qianhui Wu, Xufang Luo, Dongsheng Li, Chin-Yew Lin, Yuqing Yang, Lili Qiu. Arxiv 2023.

Learning to Compress Prompt in Natural Language Formats. Yu-Neng Chuang, Tianwei Xing, Chia-Yuan Chang, Zirui Liu, Xun Chen, Xia Hu. Arxiv 2024.

LLMLingua-2: Data Distillation for Efficient and Faithful Task-Agnostic Prompt Compression. Zhuoshi Pan, Qianhui Wu, Huiqiang Jiang, Menglin Xia, Xufang Luo, Jue Zhang, Qingwei Lin, Victor Rühle, Yuqing Yang, Chin-Yew Lin, H. Vicky Zhao, Lili Qiu, Dongmei Zhang. Arxiv 2024.

PCToolkit: A Unified Plug-and-Play Prompt Compression Toolkit of Large Language Models. Jinyi Li, Yihuai Lan, Lei Wang, Hao Wang. Arxiv 2024.

PROMPT-SAW: Leveraging Relation-Aware Graphs for Textual Prompt Compression. Muhammad Asif Ali, Zhengping Li, Shu Yang, Keyuan Cheng, Yang Cao, Tianhao Huang, Lijie Hu, Lu Yu, Di Wang. Arxiv 2024.

InstructCMP: Length Control in Sentence Compression through Instruction-based Large Language Models. Juseon-Do, Jingun Kwon, Hidetaka Kamigaito, Manabu Okumura. Arxiv 2024.

Characterizing Prompt Compression Methods for Long Context Inference. Siddharth Jha, Lutfi Eren Erdogan, Sehoon Kim, Kurt Keutzer, Amir Gholami. Arxiv 2024.

Fundamental Limits of Prompt Compression: A Rate-Distortion Framework for Black-Box Language Models. Adway Girish, Alliot Nagle, Marco Bondaschi, Michael Gastpar, Ashok Vardhan Makkuva, Hyeji Kim. Arxiv 2024.

QUITO: Accelerating Long-Context Reasoning through Query-Guided Context Compression. Wenshan Wang, Yihang Wang, Yixing Fan, Huaming Liao, Jiafeng Guo. Arxiv 2024.

QUITO-X: An Information Bottleneck-based Compression Algorithm with Cross-Attention. Yihang Wang, Xu Huang, Bowen Tian, Yixing Fan, Jiafeng Guo. Arxiv 2024.

Prompt Compression with Context-Aware Sentence Encoding for Fast and Improved LLM Inference. Barys Liskavets, Maxim Ushakov, Shuvendu Roy, Mark Klibanov, Ali Etemad, Shane Luke. Arxiv 2024.

TACO-RL: Task Aware Prompt Compression Optimization with Reinforcement Learning. Shivam Shandilya, Menglin Xia, Supriyo Ghosh, Huiqiang Jiang, Jue Zhang, Qianhui Wu, Victor Rühle. Arxiv 2024.

Parse Trees Guided LLM Prompt Compression. Wenhao Mao, Chengbin Hou, Tianyu Zhang, Xinyu Lin, Ke Tang, Hairong Lv. Arxiv 2024.

Perception Compressor:A training-free prompt compression method in long context scenarios. Jiwei Tang, Jin Xu, Tingwei Lu, Hai Lin, Yiming Zhao, Hai-Tao Zheng. Arxiv 2024.

From Reading to Compressing: Exploring the Multi-document Reader for Prompt Compression. Eunseong Choi, Sunkyung Lee, Minjin Choi, June Park, Jongwuk Lee. EMNLP 2024.

Selection-p: Self-Supervised Task-Agnostic Prompt Compression for Faithfulness and Transferability. Tsz Ting Chung, Leyang Cui, Lemao Liu, Xinting Huang, Shuming Shi, Dit-Yan Yeung. EMNLP 2024.

Style-Compress: An LLM-Based Prompt Compression Framework Considering Task-Specific Styles. Xiao Pu, Tianxing He, Xiaojun Wan. EMNLP 2024.

FTP: A Fine-grained Token-wise Pruner for Large Language Models via Token Routing. Zekai Li, Jintu Zheng, Ji Liu, Han Liu, Haowei Zhu, Zeping Li, Fuwei Yang, Haiduo Huang, Jinzhang Peng, Dong Li, Lu Tian, Emad Barsoum. Arxiv 2024.

Efficient Prompt Compression with Evaluator Heads for Long-Context Transformer Inference. Weizhi Fei, Xueyan Niu, Guoqing Xie, Yingqing Liu, Bo Bai, Wei Han. Arxiv 2025.

Knowing When to Stop: Dynamic Context Cutoff for Large Language Models. Roy Xie, Junlin Wang, Paul Rosu, Chunyuan Deng, Bolun Sun, Zihao Lin, Bhuwan Dhingra. Arxiv 2025.
       

EFPC: Towards Efficient and Flexible Prompt Compression. Yun-Hao Cao, Yangsong Wang, Shuzheng Hao, Zhenxing Li, Chengjun Zhan, Sichao Liu, Yi-Qi Hu. Arxiv 2025.

Understanding and Improving Information Preservation in Prompt Compression for LLMs. Weronika Łajewska, Momchil Hardalov, Laura Aina, Neha Anna John, Hang Su, Lluís Màrquezu. Arxiv 2025.

Saliency-driven Dynamic Token Pruning for Large Language Models. Yao Tao, Yehui Tang, Yun Wang, Mingjian Zhu, Hailin Hu, Yunhe Wang. Arxiv 2025.

Dynamic Compressing Prompts for Efficient Inference of Large Language Models. Jinwu Hu, Wei Zhang, Yufeng Wang, Yu Hu, Bin Xiao, Mingkui Tan, Qing Du. Arxiv 2025.

MOOSComp: Improving Lightweight Long-Context Compressor via Mitigating Over-Smoothing and Incorporating Outlier Scores. Fengwei Zhou, Jiafei Song, Wenjin Jason Li, Gengjian Xue, Zhikang Zhao, Yichao Lu, Bailin Na. Arxiv 2025.

An Empirical Study on Prompt Compression for Large Language Models. Zheng Zhang, Jinyi Li, Yihuai Lan, Xiang Wang, Hao Wang. Arxiv 2025.

Beyond Hard and Soft: Hybrid Context Compression for Balancing Local and Global Information Retention. Huanxuan Liao, Wen Hu, Yao Xu, Shizhu He, Jun Zhao, Kang Liu. Arxiv 2025.

QwenLong-CPRS: Towards ∞-LLMs with Dynamic Context Optimization. Weizhou Shen, Chenliang Li, Fanqi Wan, Shengyi Liao, Shaopeng Lai, Bo Zhang, Yingcheng Shi, Yuning Wu, Gang Fu, Zhansheng Li, Bin Yang, Ji Zhang, Fei Huang, Jingren Zhou, Ming Yan. Arxiv 2025.

Sentinel: Attention Probing of Proxy Models for LLM Context Compression with an Understanding Perspective. Yong Zhang, Yanwen Huang, Ning Cheng, Yang Guo, Yun Zhu, Yanmeng Wang, Shaojun Wang, Jing Xiao. Arxiv 2025.

SecurityLingua: Efficient Defense of LLM Jailbreak Attacks via Security-Aware Prompt Compression. Yucheng Li, Surin Ahn, Huiqiang Jiang, Amir H. Abdi, Yuqing Yang, Lili Qiu. Arxiv 2025.

DAC: A Dynamic Attention-aware Approach for Task-Agnostic Prompt Compression. Yi Zhao, Zuchao Li, Hai Zhao, Baoyuan Qi, Guoming Liu. ACL 2025.

ProCut: LLM Prompt Compression via Attribution Estimation. Zhentao Xu, Fengyi Li, Albert Chen, Xiaofeng Wang. Arxiv 2025.

DSPC: Dual-Stage Progressive Compression Framework for Efficient Long-Context Reasoning. Yaxin Gao, Yao Lu, Zongfei Zhang, Jiaqi Nie, Shanqing Yu, Qi Xuan. Arxiv 2025.

LongCodeZip: Compress Long Context for Code Language Models. Yuling Shi, Yichun Qian, Hongyu Zhang, Beijun Shen, Xiaodong Gu. ASE 2025.

Context Cascade Compression: Exploring the Upper Limits of Text Compression. Fanfan Liu, Haibo Qiu. Arxiv 2025.

FineZip: Pushing the Limits of Large Language Models for Practical Lossless Text Compression. Fazal Mittu, Yihuan Bu, Akshat Gupta, Ashok Devireddy, Alp Eren Ozdarendeli, Anant Singh, Gopala Anumanchipalli. Arxiv 2024.

Training-Free Long-Context Scaling of Large Language Models. Chenxin An, Fei Huang, Jun Zhang, Shansan Gong, Xipeng Qiu, Chang Zhou, Lingpeng Kong. Arxiv 2024.

ILRe: Intermediate Layer Retrieval for Context Compression in Causal Language Models. Manlai Liang, Mandi Liu, Jiangzhou Ji, Huaijun Li, Haobo Yang, Yaohan He, Jinlong Li. Arxiv 2025.

Prompts As Programs: A Structure-Aware Approach to Efficient Compile-Time Prompt Optimization. Tobias Schnabel, Jennifer Neville. Arxiv 2024.

ZipRL: Adaptive Multi-Turn Context Compression with Hindsight Response Replay. Zhexin Hu, Li Wang, Xiaohan Wang, Jiajun Chai, Xiaojun Guo, Wei Lin, Guojun Yin. Arxiv 2026.

LongAttnComp: Cross-Family Context Compression for Long-Context Reasoning. et al.. Arxiv 2026.

11.1.2 Soft Prompt / Gist / Latent Compression

Adapting Language Models to Compress Contexts. Alexis Chevalier, Alexander Wettig, Anirudh Ajith, Danqi Chen. Arxiv 2023.

Say More with Less: Understanding Prompt Learning Behaviors through Gist Compression. Xinze Li, Zhenghao Liu, Chenyan Xiong, Shi Yu, Yukun Yan, Shuo Wang, Ge Yu. Arxiv 2024.

Compressed Context Memory for Online Language Model Interaction. Jang-Hyun Kim, Junyoung Yeom, Sangdoo Yun, Hyun Oh Song. ICLR 2024.

Training LLMs over Neurally Compressed Text. Brian Lester, Jaehoon Lee, Alex Alemi, Jeffrey Pennington, Adam Roberts, Jascha Sohl-Dickstein, Noah Constant. Arxiv 2024.

Adapting LLMs for Efficient Context Processing through Soft Prompt Compression. Cangqing Wang, Yutian Yang, Ruisi Li, Dan Sun, Ruicong Cai, Yuzhu Zhang, Chengqian Fu, Lillian Floyd. Arxiv 2024.

LLoCO: Learning Long Contexts Offline. Sijun Tan, Xiuyu Li, Shishir Patil, Ziyang Wu, Tianjun Zhang, Kurt Keutzer, Joseph E. Gonzalez, Raluca Ada Popa. Arxiv 2024.

SelfCP: Compressing Long Prompt to 1/12 Using the Frozen Large Language Model Itself. Jun Gao. Arxiv 2024.

Compressing Lengthy Context With UltraGist. Peitian Zhang, Zheng Liu, Shitao Xiao, Ninglu Shao, Qiwei Ye, Zhicheng Dou. Arxiv 2024.

In-context Autoencoder for Context Compression in a Large Language Model. Tao Ge, Hu Jing, Lei Wang, Xun Wang, Si-Qing Chen, Furu Wei. ICLR 2024.

Retaining Key Information under High Compression Ratios: Query-Guided Compressor for LLMs. Zhiwei Cao, Qian Cao, Yu Lu, Ningxin Peng, Luyang Huang, Shanbo Cheng, Jinsong Su. Arxiv 2024.

Recurrent Context Compression: Efficiently Expanding the Context Window of LLM. Chensen Huang, Guibo Zhu, Xuepeng Wang, Yifei Luo, Guojing Ge, Haoran Chen, Dong Yi, Jinqiao Wang. Arxiv 2024.

LoCoCo: Dropping In Convolutions for Long Context Compression. Ruisi Cai, Yuandong Tian, Zhangyang Wang, Beidi Chen. Arxiv 2024.

In-Context Former: Lightning-fast Compressing Context for Large Language Model. Xiangfeng Wang, Zaiyi Chen, Zheyong Xie, Tong Xu, Yongyi He, Enhong Chen. Arxiv 2024.

PromptIntern: Saving Inference Costs by Internalizing Recurrent Prompt during Large Language Model Fine-tuning. Jiaru Zou, Mengyu Zhou, Tao Li, Shi Han, Dongmei Zhang. Arxiv 2024.

Concise and Precise Context Compression for Tool-Using Language Models. Yang Xu, Yunlong Feng, Honglin Mu, Yutai Hou, Yitong Li, Xinghao Wang, Wanjun Zhong, Zhongyang Li, Dandan Tu, Qingfu Zhu, Min Zhang, Wanxiang Che. Arxiv 2024.

A Silver Bullet or a Compromise for Full Attention? A Comprehensive Study of Gist Token-based Context Compression. Chenlong Deng, Zhisong Zhang, Kelong Mao, Shuaiyi Li, Xinting Huang, Dong Yu, Zhicheng Dou. Arxiv 2024.

LCIRC: A Recurrent Compression Approach for Efficient Long-form Context and Query Dependent Modeling in LLMs. Sumin An, Junyoung Sung, Wonpyo Park, Chanjun Park, Paul Hongsuck Seo. NAACL 2025.

DAST: Context-Aware Compression in LLMs via Dynamic Allocation of Soft Tokens. Shaoshen Chen, Yangning Li, Zishan Xu, Yinghui Li, Xin Su, Zifei Shan, Hai-tao Zheng. Arxiv 2025.

Cramming 1568 Tokens into a Single Vector and Back Again: Exploring the Limits of Embedding Space Capacity. Yuri Kuratov, Mikhail Arkhipov, Aydar Bulatov, Mikhail Burtsev. Arxiv 2025.

Lossless Token Sequence Compression via Meta-Tokens. John Harvill, Ziwei Fan, Hao Wang, Yizhou Sun, Hao Ding, Luke Huan, Anoop Deoras. Arxiv 2025.

Simple Context Compression: Mean-Pooling and Multi-Ratio Training. Yair Feldman, Yoav Artzi. Arxiv 2025.

Large Language Model as Token Compressor and Decompressor. Wenbing Li, Zikai Song, Jielei Zhang, Tianhao Zhao, Junkai Lin, Yiran Wang, Wei Yang. Arxiv 2026.

Density-aware Soft Context Compression with Semi-Dynamic Compression Ratio. Yijiong Yu, Shuai Yuan, Jie Zheng, Huazheng Wang, Ji Pei. Arxiv 2026.

Latent Context Compilation: Distilling Long Context into Compact Portable Memory. Zeju Li, Yizhou Zhou, Qiang Xu. Arxiv 2026.

Adaptive Multi-Resolution Procedural Knowledge Compression for Large Language Models. Changyue Wang, Weihang Su, Qingyao Ai, Yichen Tang, Runzhong Qiao, Xuancheng Li, Min Zhang, Yiqun Liu. Arxiv 2026.

End-to-End Context Compression at Scale. Ang Li, Sean McLeish, Haozhe Chen, Nimit Kalra, Zaiqian Chen, Artem Gazizov, Venkata Anoop Suhas Kumar Morisetty, Bhavya Kailkhura, Harshitha Menon, Zhuang Liu, Brian R. Bartoldson, Tom Goldstein, Sanae Lotfi, Micah Goldblum, Pavel Izmailov. Arxiv 2026.

11.1.3 Visual & Multimodal Token Compression

AgentOCR: Reimagining Agent History via Optical Self-Compression. Lang Feng, Fuchao Yang, Feng Chen, Xin Cheng, Haiyang Xu, Zhenglin Wan, Ming Yan, Bo An. Arxiv 2026.

SpeechPrune: Context-aware Token Pruning for Speech Information Retrieval. Yueqian Lin, Yuzhe Fu, Jingyang Zhang, Yudong Liu, Jianyi Zhang, Jingwei Sun, Hai "Helen" Li, Yiran Chen. Arxiv 2024.

Layer- and Timestep-Adaptive Differentiable Token Compression Ratios for Efficient Diffusion Transformers. Haoran You, Connelly Barnes, Yuqian Zhou, Yan Kang, Zhenbang Du, Wei Zhou, Lingzhi Zhang, Yotam Nitzan, Xiaoyang Liu, Zhe Lin, Eli Shechtman, Sohrab Amirghodsi, Yingyan Celine Lin. Arxiv 2024.

ETC: Extreme Token Compression via Task-aware Visual Information Distillation in VLMs. Yiling Gao, Hongchen Wei, Zhenzhong Chen. Arxiv 2026.

RESTORE: Improving Visual Token Reduction via Rectifying Distortions for Efficient Multimodal LLM Inference. Hyeonwoo Cho, DongHyeon Baek, Yewon Kim, Bumsub Ham. ICML 2026.

Token Pruning in Multimodal Large Language Models: Are We Solving the Right Problem?. Zichen Wen, Yifeng Gao, Weijia Li, Conghui He, Linfeng Zhang. Arxiv 2025.

FCoT-VL: Advancing Text-oriented Large Vision-Language Models with Efficient Visual Token Compression. Jianjian Li, Junquan Fan, Feng Tang, Gang Huang, Shitao Zhu, Songlin Liu, Nian Xie, Wulong Liu, Yong Liao. Arxiv 2025.

DivPrune: Diversity-based Visual Token Pruning for Large Multimodal Models. Saeed Ranjbar Alvar, Gursimran Singh, Mohammad Akbari, Yong Zhang. Arxiv 2025.

Hybrid-Level Instruction Injection for Video Token Compression in Multi-modal Large Language Models. Zhihang Liu, Chen-Wei Xie, Pandeng Li, Liming Zhao, Longxiang Tang, Yun Zheng, Chuanbin Liu, Hongtao Xie. CVPR 2025.

Token Dynamics: Towards Efficient and Dynamic Video Token Representation for Video Large Language Models. Haichao Zhang, Zhuowei Li, Dimitris Metaxas, Yun Fu. Arxiv 2025.

Fwd2Bot: LVLM Visual Token Compression with Double Forward Bottleneck. Adrian Bulat, Yassine Ouali, Georgios Tzimiropoulos. Arxiv 2025.

Token Sequence Compression for Efficient Multimodal Computing. Yasmine Omri, Parth Shroff, Thierry Tambe. Arxiv 2025.

Video Compression Commander: Plug-and-Play Inference Acceleration for Video Large Language Models. Xuyang Liu, Yiyu Wang, Junpeng Ma, Linfeng Zhang. Arxiv 2025.

METok: Multi-Stage Event-based Token Compression for Efficient Long Video Understanding. Mengyue Wang, Shuo Chen, Kristian Kersting, Volker Tresp, Yunpu Ma. Arxiv 2025.

DeepSeek-OCR: Contexts Optical Compression. Haoran Wei, Yaofeng Sun, Yukun Li. Arxiv 2025.

See the Text: From Tokenization to Visual Reading. Ling Xing, Alex Jinpeng Wang, Rui Yan, Hongyu Qu, Zechao Li, Jinhui Tang. Arxiv 2025.

Visual Text Compression as Measure Transport. Lv Tang, Tianyi Zheng, Yang Liu, Bo Li, Xingyu Li. Arxiv 2026.

Look Less, Reason More: Block-wise Attention Skipping for Efficient Multimodal LLMs. Jie Ma, Zhike Qiu, Jiayi Ji, Xiaoshuai Sun, Rongrong Ji. Arxiv 2026.

VisCo: Leveraging Large Language Models as Intrinsic Encoders for Visual Token Compression. Yupeng Zheng, Kai Zou, Bin Liu, Nenghai Yu. Arxiv 2026.

AnchorPrune: Relevance-Anchored Contextual Expansion for Visual Token Pruning. Kyuan Oh, Bumsoo Kim. Arxiv 2026.

LASER: A Corrective Lens for LVLMs via Visual Attention Preservation and Sink Suppression. Bowen Yuan, Zijian Wang, Yadan Luo, Shijie Wang, Zi Huang. Arxiv 2026.

Do All Visual Tokens Matter Equally? Object-Evidence Preserving Token Merging for Vision-Language Retrieval. Suhyeong Park, Junha Jung, Jungwoo Park, Jaewoo Kang. Arxiv 2026.

11.1.4 RAG / KV-Aware Compression

Compressing Long Context for Enhancing RAG with AMR-based Concept Distillation. Kaize Shi, Xueyao Sun, Qing Li, Guandong Xu. Arxiv 2024.

Improving Long Text Understanding with Knowledge Distilled from Summarization Model. Yan Liu, Yazheng Yang, Xiaokang Chen. Arxiv 2024.

xRAG: Extreme Context Compression for Retrieval-augmented Generation with One Token. Xin Cheng, Xun Wang, Xingxing Zhang, Tao Ge, Si-Qing Chen, Furu Wei, Huishuai Zhang, Dongyan Zhao. Arxiv 2024.

Context Embeddings for Efficient Answer Generation in RAG. David Rau, Shuai Wang, Hervé Déjean, Stéphane Clinchant. Arxiv 2024.

AdaComp: Extractive Context Compression with Adaptive Predictor for Retrieval-Augmented Large Language Models. Qianchi Zhang, Hainan Zhang, Liang Pang, Hongwei Zheng, Zhiming Zheng. Arxiv 2024.

Familiarity-aware Evidence Compression for Retrieval Augmented Generation. Dongwon Jung, Qin Liu, Tenghao Huang, Ben Zhou, Muhao Chen. Arxiv 2024.

EXIT: Context-Aware Extractive Compression for Enhancing Retrieval-Augmented Generation. Taeho Hwang, Sukmin Cho, Soyeong Jeong, Hoyun Song, SeungYoon Han, Jong C. Park. Arxiv 2024.

PISCO: Pretty Simple Compression for Retrieval-Augmented Generation. Maxime Louis, Hervé Déjean, Stéphane Clinchant. Arxiv 2025.

Provence: efficient and robust context pruning for retrieval-augmented generation. Nadezhda Chirkova, Thibault Formal, Vassilina Nikoulina, Stéphane Clinchant. ICLR 2025.

AttentionRAG: Attention-Guided Context Pruning in Retrieval-Augmented Generation. Yixiong Fang, Tianran Sun, Yuling Shi, Xiaodong Gu. Arxiv 2025.

Efficient Dynamic Clustering-Based Document Compression for Retrieval-Augmented-Generation. Weitao Li, Kaiming Liu, Xiangyu Zhang, Xuanyu Lei, Weizhi Ma, Yang Liu. Arxiv 2025.

ACoRN: Noise-Robust Abstractive Compression in Retrieval-Augmented Language Models. Singon Kim, Gunho Jung, Seong-Whan Lee. Arxiv 2025.

SARA: Selective and Adaptive Retrieval-augmented Generation with Context Compression. Yiqiao Jin, Kartik Sharma, Vineeth Rakesh, Yingtong Dou, Menghai Pan, Mahashweta Das, Srijan Kumar. Arxiv 2025.

AttnComp: Attention-Guided Adaptive Context Compression for Retrieval-Augmented Generation. Lvzhou Luo, Yixuan Cao, Ping Luo. EMNLP 2025.

Prompt Compression for Large Language Models: A Survey. Zongqian Li, Yinhong Liu, Yixuan Su, Nigel Collier. Arxiv 2024.

What to Keep, What to Forget: A Rate--Distortion View of Memory Compaction in LLMs and Agents. Ashwin Gerard Colaco, Nada Lahjouji. Arxiv 2026.

MemoSight: Unifying Context Compression and Multi Token Prediction for Reasoning Acceleration. Xinyu Liu, Xin Liu, Bo Jin, Runsong Zhao, Pengcheng Huang, Junhao Ruan, Bei Li, Chunyang Xiao, Chenglong Wang, Tong Xiao, Jingbo Zhu. Arxiv 2026.

12. Model Compression for Long Context
12.1 Quantization

AWQ: Activation-aware Weight Quantization for LLM Compression and Acceleration. Ji Lin, Jiaming Tang, Haotian Tang, Shang Yang, Wei-Ming Chen, Wei-Chen Wang, Guangxuan Xiao, Xingyu Dang, Chuang Gan, Song Han. MLSys 2024 Best Paper Award.

Hyper Compressed Fine-Tuning of Large Foundation Models with Quantum Inspired Adapters. Snehal Raj, Brian Coyle. Arxiv 2025.

NestQuant: Nested Lattice Quantization for Matrix Products and LLMs. Semyon Savkin, Eitan Porat, Or Ordentlich, Yury Polyanskiy. Arxiv 2025.

1bit-Merging: Dynamic Quantized Merging for Large Language Models. Shuqi Liu, Han Wu, Bowei He, Zehua Liu, Xiongwei Han, Mingxuan Yuan, Linqi Song. Arxiv 2025.

Compression Scaling Laws: Unifying Sparsity and Quantization. Elias Frantar, Utku Evci, Wonpyo Park, Neil Houlsby, Dan Alistarh. Arxiv 2025.

QuEST: Stable Training of LLMs with 1-Bit Weights and Activations. Andrei Panferov, Jiale Chen, Soroush Tabesh, Roberto L. Castro, Mahdi Nikdan, Dan Alistarh. Arxiv 2025.

70% Size, 100% Accuracy: Lossless LLM Compression for Efficient GPU Inference via Dynamic-Length Float. Tianyi Zhang, Yang Sui, Shaochen Zhong, Vipin Chaudhary, Xia Hu, Anshumali Shrivastava. Arxiv 2025.

12.2 Distillation / Pruning

DSFormer: Effective Compression of Text-Transformers by Dense-Sparse Weight Factorization. Rahul Chand, Yashoteja Prabhu, Pratyush Kumar. Arxiv 2023.

LLM-Pruner: On the Structural Pruning of Large Language Models. Xinyin Ma, Gongfan Fang, Xinchao Wang. NeurIPS 2023.

Compressing Large Language Models by Streamlining the Unimportant Layer. Xiaodong Chen, Yuxuan Hu, Jing Zhang. Arxiv 2024.

Feature-based Low-Rank Compression of Large Language Models via Bayesian Optimization. Yixin Ji, Yang Xiang, Juntao Li, Wei Chen, Zhongyi Liu, Kehai Chen, Min Zhang. ACL 2024.

Your Transformer is Secretly Linear. Anton Razzhigaev, Matvey Mikhalchuk, Elizaveta Goncharova, Nikolai Gerasimenko, Ivan Oseledets, Denis Dimitrov, Andrey Kuznetsov. Arxiv 2024.

Merging Feed-Forward Sublayers for Compressed Transformers. Neha Verma, Kenton Murray, Kevin Duh. Arxiv 2025.

FlexiGPT: Pruning and Extending Large Language Models with Low-Rank Weight Sharing. James Seale Smith, Chi-Heng Lin, Shikhar Tuli, Haris Jeelani, Shangqian Gao, Yilin Shen, Hongxia Jin, Yen-Chang Hsu. NAACL 2025.

TensorLLM: Tensorising Multi-Head Attention for Enhanced Reasoning and Compression in LLMs. Yuxuan Gu, Wuyang Zhou, Giorgos Iacovides, Danilo Mandic. Arxiv 2025.

You Only Prune Once: Designing Calibration-Free Model Compression With Policy Learning. Ayan Sengupta, Siddhant Chaudhary, Tanmoy Chakraborty. ICLR 2025.

Mamba-Shedder: Post-Transformer Compression for Efficient Selective Structured State Space Models. J. Pablo Muñoz, Jinjie Yuan, Nilesh Jain. NAACL 2025.

TAID: Temporally Adaptive Interpolated Distillation for Efficient Knowledge Transfer in Language Models. Makoto Shing, Kou Misaki, Han Bao, Sho Yokoi, Takuya Akiba. ICLR 2025.

AdaSVD: Adaptive Singular Value Decomposition for Large Language Models. Zhiteng Li, Mingyuan Xia, Jingyuan Zhang, Zheng Hui, Linghe Kong, Yulun Zhang, Xiaokang Yang. Arxiv 2025.

Activation-Informed Merging of Large Language Models. Amin Heyrani Nobari, Kaveh Alimohammadi, Ali ArjomandBigdeli, Akash Srivastava, Faez Ahmed, Navid Azizan. Arxiv 2025.

Adapt-Pruner: Adaptive Structural Pruning for Efficient Small Language Model Training. Boyao Wang, Rui Pan, Shizhe Diao, Xingyuan Pan, Jipeng Zhang, Renjie Pi, Tong Zhang. Arxiv 2025.

DarwinLM: Evolutionary Structured Pruning of Large Language Models. Shengkun Tang, Oliver Sieberling, Eldar Kurtic, Zhiqiang Shen, Dan Alistarh. Arxiv 2025.

Contextual Compression Encoding for Large Language Models: A Novel Framework for Multi-Layered Parameter Space Pruning. Barnaby Schmitt, Alistair Grosvenor, Matthias Cunningham, Clementine Walsh, Julius Pembrokeshire, Jonathan Teel. Arxiv 2025.

Forget the Data and Fine-Tuning! Just Fold the Network to Compress. Dong Wang, Haris Šikić, Lothar Thiele, Olga Saukh. ICLR 2025.

Every Expert Matters: Towards Effective Knowledge Distillation for Mixture-of-Experts Language Models. Gyeongman Kim, Gyouk Chu, Eunho Yang. Arxiv 2025.

When Compression Meets Model Compression: Memory-Efficient Double Compression for Large Language Models. Weilan Wang, Yu Mao, Dongdong Tang, Hongchao Du, Nan Guan, Chun Jason Xue. Arxiv 2025.

Optimizing Singular Spectrum for Large Language Model Compression. Dengjie Li, Tiancheng Shen, Yao Zhou, Baisong Yang, Zhongying Liu, Masheng Yang, Bernard Ghanem, Yibo Yang, Yujie Zhong, Ming-Hsuan Yang. Arxiv 2025.

Delta Decompression for MoE-based LLMs Compression. Hao Gu, Wei Li, Lujun Li, Qiyuan Zhu, Mark Lee, Shengjie Sun, Wei Xue, Yike Guo. Arxiv 2025.

The Lottery LLM Hypothesis, Rethinking What Abilities Should LLM Compression Preserve?. Zhenheng Tang, Xiang Liu, Qian Wang, Peijie Dong, Bingsheng He, Xiaowen Chu, Bo Li. ICLR 2025.

Compressing Language Models for Specialized Domains. Miles Williams, George Chrysostomou, Vitor Jeronymo, Nikolaos Aletras. Arxiv 2025.

DeRS: Towards Extremely Efficient Upcycled Mixture-of-Experts Models. Yongqi Huang, Peng Ye, Chenyu Huang, Jianjian Cao, Lin Zhang, Baopu Li, Gang Yu, Tao Chen. CVPR 2025.

Efficiently Editing Mixture-of-Experts Models with Compressed Experts. Yifei He, Yang Liu, Chen Liang, Hany Hassan Awadalla. Arxiv 2025.

IDEA Prune: An Integrated Enlarge-and-Prune Pipeline in Generative Language Model Pretraining. Yixiao Li, Xianzhi Du, Ajay Jaiswal, Tao Lei, Tuo Zhao, Chong Wang, Jianyu Wang. Arxiv 2025.

Towards Extreme Pruning of LLMs with Plug-and-Play Mixed Sparsity. Chi Xu, Gefei Zhang, Yantong Zhu, Luca Benini, Guosheng Hu, Yawei Li, Zhihong Zhang. Arxiv 2025.

SVD-LLM V2: Optimizing Singular Value Truncation for Large Language Model Compression. Xin Wang, Samiul Alam, Zhongwei Wan, Hui Shen, Mi Zhang. NAACL 2025.

ClusComp: A Simple Paradigm for Model Compression and Efficient Finetuning. Baohao Liao, Christian Herold, Seyyed Hadi Hashemi, Stefan Vasilev, Shahram Khadivi, Christof Monz. Arxiv 2025.

Large Language Model Compression via the Nested Activation-Aware Decomposition. Jun Lu, Tianyi Xu, Bill Ding, David Li, Yu Kang. Arxiv 2025.

Compression Laws for Large Language Models. Ayan Sengupta, Siddhant Chaudhary, Tanmoy Chakraborty. Arxiv 2025.

Thanos: A Block-wise Pruning Algorithm for Efficient Large Language Model Compression. Ivan Ilin, Peter Richtarik. Arxiv 2025.

Efficient Hybrid Language Model Compression through Group-Aware SSM Pruning. Ali Taghibakhshi, Sharath Turuvekere Sreenivas, Saurav Muralidharan, Marcin Chochowski, Yashaswi Karnati, Raviraj Joshi, Ameya Sunil Mahabaleshwarkar, Zijia Chen, Yoshi Suhara, Oluwatobi Olabiyi, Daniel Korzekwa, Mostofa Patwary, Mohammad Shoeybi, Jan Kautz, Bryan Catanzaro, Ashwath Aithal, Nima Tajbakhsh, Pavlo Molchanov. Arxiv 2025.

From Large to Super-Tiny: End-to-End Optimization for Cost-Efficient LLMs. Jiliang Ni, Jiachen Pu, Zhongyi Yang, Kun Zhou, Hui Wang, Xiaoliang Xiao, Dakui Wang, Xin Li, Jingfeng Luo, Conggang Hu. Arxiv 2025.

ImPart: Importance-Aware Delta-Sparsification for Improved Model Compression and Merging in LLMs. Yan Yang, Yixia Li, Hongru Wang, Xuetao Wei, Jianqiao Yu, Yun Chen, Guanhua Chen. Arxiv 2025.

Efficient LLMs with AMP: Attention Heads and MLP Pruning. Leandro Giusti Mugnaini, Bruno Lopes Yamamoto, Lucas Lauton de Alcantara, Victor Zacarias, Edson Bollis, Lucas Pellicer, Anna Helena Reali Costa, Artur Jordao. IJCNN 2025.

ParamΔ for Direct Weight Mixing: Post-Train Large Language Model at Zero Cost. Sheng Cao, Mingrui Wu, Karthik Prasad, Yuandong Tian, Zechun Liu. ICLR 2025.

ReplaceMe: Network Simplification via Layer Pruning and Linear Transformations. Dmitriy Shopkhoev, Ammar Ali, Magauiya Zhussip, Valentin Malykh, Stamatios Lefkimmiatis, Nikos Komodakis, Sergey Zagoruyko. Arxiv 2025.

Activation-Guided Consensus Merging for Large Language Models. Yuxuan Yao, Shuqi Liu, Zehua Liu, Qintong Li, Mingyang Liu, Xiongwei Han, Zhijiang Guo, Han Wu, Linqi Song. Arxiv 2025.

Breaking the Compression Ceiling: Data-Free Pipeline for Ultra-Efficient Delta Compression. Xiaohui Wang, Peng Ye, Chenyu Huang, Shenghe Zheng, Bo Zhang, Wanli Ouyang, Tao Chen. Arxiv 2025.

LLM Compression: How Far Can We Go in Balancing Size and Performance?. Sahil Sk, Debasish Dhal, Sonal Khosla, Sk Shahid, Sambit Shekhar, Akash Dhaka, Shantipriya Parida, Dilip K. Prasad, Ondřej Bojar. Arxiv 2025.

One Shot vs. Iterative: Rethinking Pruning Strategies for Model Compression. Mikołaj Janusz, Tomasz Wojnar, Yawei Li, Luca Benini, Kamil Adamczewski. Arxiv 2025.

The Thinking Spectrum: An Empirical Study of Tunable Reasoning in LLMs through Model Merging. Xiaochong Lan, Yu Zheng, Shiteng Cao, Yong Li. Arxiv 2025.

E3-Pruner: Towards Efficient, Economical, and Effective Layer Pruning for Large Language Models. Tao Yuan, Haoli Bai, Yinfei Pan, Xuyang Cao, Tianyu Zhang, Lu Hou, Ting Hu, Xianzhi Yu. Arxiv 2025.

Optimizing LLMs for Resource-Constrained Environments: A Survey of Model Compression Techniques. Sanjay Surendranath Girija, Shashank Kapoor, Lakshit Arora, Dipen Pradhan, Aman Raj, Ankit Shetgaonkar. IEEE COMPSAC 2025.

OpenBA-V2: Reaching 77.3% High Compression Ratio with Fast Multi-Stage Pruning. Dan Qiao, Yi Su, Pinzheng Wang, Jing Ye, Wenjing Xie, Yuechi Zhou, Yuyang Ding, Zecheng Tang, Jikai Wang, Yixin Ji, Yue Wang, Pei Guo, Zechen Sun, Zikang Zhang, Juntao Li, Pingfu Chao, Wenliang Chen, Guohong Fu, Guodong Zhou, Qiaoming Zhu, Min Zhang. Arxiv 2024.

Rethinking Kullback-Leibler Divergence in Knowledge Distillation for Large Language Models. Taiqiang Wu, Chaofan Tao, Jiahao Wang, Zhe Zhao, Ngai Wong. Arxiv 2024.

13. Long Reasoning (Long CoT)
13.1 Efficient Long CoT: Compression, Budgeting & Early Exit

Reasoning Path Compression: Compressing Generation Trajectories for Efficient LLM Reasoning. Jiwon Song, Dongwon Jo, Yulhwa Kim, Jae-Joon Kim. Arxiv 2025.

Can Pruning Improve Reasoning? Revisiting Long-CoT Compression with Capability in Mind for Better Reasoning. Shangziqi Zhao, Jiahao Yuan, Guisong Yang, Usman Naseem. Arxiv 2025.

FlashThink: An Early Exit Method For Efficient Reasoning. Guochao Jiang, Guofeng Quan, Zepeng Ding, Ziqin Luo, Dixuan Wang, Zheng Hu. Arxiv 2025.

Not All Tokens Are What You Need In Thinking. Hang Yuan, Bin Yu, Haotian Li, Shijun Yang, Christina Dan Wang, Zhou Yu, Xueyin Xu, Weizhen Qi, Kai Chen. Arxiv 2025.

TrimR: Verifier-based Training-Free Thinking Compression for Efficient Test-Time Scaling. Weizhe Lin, Xing Li, Zhiyuan Yang, Xiaojin Fu, Hui-Ling Zhen, Yaoyuan Wang, Xianzhi Yu, Wulong Liu, Xiaosong Li, Mingxuan Yuan. Arxiv 2025.

Efficient Long CoT Reasoning in Small Language Models. Zhaoyang Wang, Jinqi Jiang, Tian Qiu, Hui Liu, Xianfeng Tang, Huaxiu Yao. Arxiv 2025.

Efficient Reasoning via Chain of Unconscious Thought. Ruihan Gong, Yue Liu, Wenjie Qu, Mingzhe Du, Yufei He, Yingwei Ma, Yulin Chen, Xiang Liu, Yi Wen, Xinfeng Li, Ruidong Wang, Xinzhong Zhu, Bryan Hooi, Jiaheng Zhang. Arxiv 2025.

System-1.5 Reasoning: Traversal in Language and Latent Spaces with Dynamic Shortcuts. Xiaoqiang Wang, Suyuchen Wang, Yun Zhu, Bang Liu. Arxiv 2025.

Optimizing Length Compression in Large Reasoning Models. Zhengxiang Cheng, Dongping Chen, Mingyang Fu, Tianyi Zhou. Arxiv 2025.

From Long to Short: LLMs Excel at Trimming Own Reasoning Chains. Wei Han, Geng Zhan, Sicheng Yu, Chenyu Wang, Bryan Hooi. Arxiv 2025.

Reasoning Efficiently Through Adaptive Chain-of-Thought Compression: A Self-Optimizing Framework. Kerui Huang, Shuhan Liu, Xing Hu, Tongtong Xu, Lingfeng Bao, Xin Xia. Arxiv 2025.

From Long to Lean: Performance-aware and Adaptive Chain-of-Thought Compression via Multi-round Refinement. Jianzhi Yan, Le Liu, Youcheng Pan, Shiwei Chen, Zike Yuan, Yang Xiang, Buzhou Tang. Arxiv 2025.

Chain-of-Thought Compression Should Not Be Blind: V-Skip for Efficient Multimodal Reasoning via Dual-Path Anchoring. Dongxu Zhang, Yiding Sun, Cheng Tan, Wenbiao Yan, Ning Yang, Jihua Zhu, Hiajun Zhang. Arxiv 2026.

Efficient Long-Decoding Inference with Reasoning-Aware Attention Sparsity. Junhao Hu, Wenrui Huang, Weidong Wang, Zhenwen Li, Tiancheng Hu, Zhixia Liu, Xusheng Chen, Tao Xie, Yizhou Shan. Arxiv 2025.

TokenSkip: Controllable Chain-of-Thought Compression in LLMs. Heming Xia, Yongqi Li, Chak Tou Leong, Wenjie Wang, Wenjie Li. Arxiv 2025.

LightThinker: Thinking Step-by-Step Compression. Jintian Zhang, Yuqi Zhu, Mengshu Sun, Yujie Luo, Shuofei Qiao, Lun Du, Da Zheng, Huajun Chen, Ningyu Zhang. Arxiv 2025.

PENCIL: Long Thoughts with Short Memory. Chenxiao Yang, Nathan Srebro, David McAllester, Zhiyuan Li. Arxiv 2025.

Thought Manipulation: External Thought Can Be Efficient for Large Reasoning Models. Yule Liu, Jingyi Zheng, Zhen Sun, Zifan Peng, Wenhan Dong, Zeyang Sha, Shiwen Cui, Weiqiang Wang, Xinlei He. Arxiv 2025.

Prolonged Reasoning Is Not All You Need: Certainty-Based Adaptive Routing for Efficient LLM/MLLM Reasoning. Jinghui Lu, Haiyang Yu, Siliang Xu, Shiwei Ran, Guozhi Tang, Siqi Wang, Bin Shan, Teng Fu, Hao Feng, Jingqun Tang, Han Wang, Can Huang. Arxiv 2025.

ThinkLess: A Training-Free Inference-Efficient Method for Reducing Reasoning Redundancy. Gengyang Li, Yifeng Gao, Yuming Li, Yunfang Wu. Arxiv 2025.

When to Continue Thinking: Adaptive Thinking Mode Switching for Efficient Reasoning. Xiaoyun Zhang, Jingqing Ruan, Xing Ma, Yawen Zhu, Haodong Zhao, Hao Li, Jiansong Chen, Ke Zeng, Xunliang Cai. Arxiv 2025.

Don't Overthink it. Preferring Shorter Thinking Chains for Improved LLM Reasoning. Michael Hassid, Gabriel Synnaeve, Yossi Adi, Roy Schwartz. Arxiv 2025.

A*-Thought: Efficient Reasoning via Bidirectional Compression for Low-Resource Settings. Xiaoang Xu, Shuo Wang, Xu Han, Zhenghao Liu, Huijia Wu, Peipei Li, Zhiyuan Liu, Maosong Sun, Zhaofeng He. Arxiv 2025.

AutoL2S: Auto Long-Short Reasoning for Efficient Large Language Models. Feng Luo, Yu-Neng Chuang, Guanchu Wang, Hoang Anh Duy Le, Shaochen Zhong, Hongyi Liu, Jiayi Yuan, Yang Sui, Vladimir Braverman, Vipin Chaudhary, Xia Hu. Arxiv 2025.

Self-Route: Automatic Mode Switching via Capability Estimation for Efficient Reasoning. Yang He, Xiao Ding, Bibo Cai, Yufei Zhang, Kai Xiong, Zhouhao Sun, Bing Qin, Ting Liu. Arxiv 2025.

TL;DR: Too Long, Do Re-weighting for Efficient LLM Reasoning Compression. Zhong-Zhi Li, Xiao Liang, Zihao Tang, Lei Ji, Peijie Wang, Haotian Xu, Xing W, Haizhen Huang, Weiwei Deng, Ying Nian Wu, Yeyun Gong, Zhijiang Guo, Xiao Liu, Fei Yin, Cheng-Lin Liu. Arxiv 2025.

Long or short CoT? Investigating Instance-level Switch of Large Reasoning Models. Ruiqi Zhang, Changyi Xiao, Yixin Cao. Arxiv 2025.

AALC: Large Language Model Efficient Reasoning via Adaptive Accuracy-Length Control. Ruosen Li, Ziming Luo, Quan Zhang, Ruochen Li, Ben Zhou, Ali Payani, Xinya Du. Arxiv 2025.

Do Thinking Tokens Help or Trap? Towards More Efficient Large Reasoning Model. Bowen Ding, Yuhan Chen, Futing Wang, Lingfeng Ming, Tao Lin. Arxiv 2025.

Pruning the Unsurprising: Efficient Code Reasoning via First-Token Surprisal. Wenhao Zeng, Yaoning Wang, Chao Hu, Yuling Shi, Chengcheng Wan, Hongyu Zhang, Xiaodong Gu. Arxiv 2025.

SABER: Switchable and Balanced Training for Efficient LLM Reasoning. Kai Zhao, Yanjun Zhao, Jiaming Song, Shien He, Lusheng Zhang, Qiang Zhang, Tianjiao Li. Arxiv 2025.

Stop Spinning Wheels: Mitigating LLM Overthinking via Mining Patterns for Early Reasoning Exit. Zihao Wei, Liang Pang, Jiahao Liu, Jingcheng Deng, Shicheng Xu, Zenghao Duan, Jingang Wang, Fei Sun, Xunliang Cai, Huawei Shen, Xueqi Cheng. Arxiv 2025.

DRQA: Dynamic Reasoning Quota Allocation for Controlling Overthinking in Reasoning Large Language Models. Kaiwen Yan, Xuanqing Shi, Hongcheng Guo, Wenxuan Wang, Zhuosheng Zhang, Chengwei Qin. Arxiv 2025.

ADaPT: Token-Level Decoupling for Efficient Large Reasoning Models. Tingyun Li, Zishang Jiang, Jinyi Han, Xinyi Wang, Sihang Jiang, Han Xia, Zhaoqian Dai, Shuguang Ma, Fei Yu, Jiaqing Liang, Yanghua Xiao. Arxiv 2026.

BudgetThinker: Empowering Budget-aware LLM Reasoning with Control Tokens. Hao Wen, Xinrui Wu, Yi Sun, Feifei Zhang, Liye Chen, Jie Wang, Yunxin Liu, Ya-Qin Zhang, Yuanchun Li. Arxiv 2025.

SmartSwitch: Advancing LLM Reasoning by Overcoming Underthinking via Promoting Deeper Thought Exploration. Xichen Zhang, Sitong Wu, Haoru Tan, Shaozuo Yu, Yinghao Zhu, Ziyi He, Jiaya Jia. Arxiv 2025.

Dynamic Early Exit in Reasoning Models. Chenxu Yang, Qingyi Si, Yongjie Duan, Zheliang Zhu, Chenyu Zhu, Zheng Lin, Li Cao, Weiping Wang. Arxiv 2025.

ThinkSwitcher: When to Think Hard, When to Think Fast. Guosheng Liang, Longguang Zhong, Ziyi Yang, Xiaojun Quan. Arxiv 2025.

ARM: Adaptive Reasoning Model. Siye Wu, Jian Xie, Yikai Zhang, Aili Chen, Kai Zhang, Yu Su, Yanghua Xiao. Arxiv 2025.

Think or Not? Exploring Thinking Efficiency in Large Reasoning Models via an Information-Theoretic Lens. Xixian Yong, Xiao Zhou, Yingying Zhang, Jinlin Li, Yefeng Zheng, Xian Wu. Arxiv 2025.

AlphaOne: Reasoning Models Thinking Slow and Fast at Test Time. Junyu Zhang, Runpei Dong, Han Wang, Xuying Ning, Haoran Geng, Peihao Li, Xialin He, Yutong Bai, Jitendra Malik, Saurabh Gupta, Huan Zhang. Arxiv 2025.

Adaptive Deep Reasoning: Triggering Deep Thinking When Needed. Yunhao Wang, Yuhao Zhang, Tinghao Yu, Can Xu, Feng Zhang, Fengzong Lian. Arxiv 2025.

Route to Reason: Adaptive Routing for LLM and Reasoning Strategy Selection. Zhihong Pan, Kai Zhang, Yuze Zhao, Yupeng Han. Arxiv 2025.

Adaptive Termination for Multi-round Parallel Reasoning: An Universal Semantic Entropy-Guided Framework. Zenan Xu, Zexuan Qiu, Guanhua Huang, Kun Li, Siheng Li, Chenchen Zhang, Kejiao Li, Qi Yi, Yuhao Jiang, Bo Zhou, Fengzong Lian, Zhanhui Kang. Arxiv 2025.

Aware First, Think Less: Dynamic Boundary Self-Awareness Drives Extreme Reasoning Efficiency in Large Language Models. Qiguang Chen, Dengyun Peng, Jinhao Liu, HuiKang Su, Jiannan Guan, Libo Qin, Wanxiang Che. Arxiv 2025.

ThinkDial: An Open Recipe for Controlling Reasoning Effort in Large Language Models. Qianyu He, Siyu Yuan, Xuefeng Li, Mingxuan Wang, Jiangjie Chen. Arxiv 2025.

Early Stopping Chain-of-thoughts in Large Language Models. Minjia Mao, Bowen Yin, Yu Zhu, Xiao Fang. Arxiv 2025.

Fast Thinking for Large Language Models. Haoyu Zheng, Zhuonan Wang, Yuqian Yuan, Tianwei Lin, Wenqiao Zhang, Zheqi Lv, Juncheng Li, Siliang Tang, Yueting Zhuang, Hongyang He. Arxiv 2025.

Think When You Need: Self-Adaptive Chain-of-Thought Learning. Junjie Yang, Ke Lin, Xing Yu. Arxiv 2025.

SmartThinker: Progressive Chain-of-Thought Length Calibration for Efficient Large Language Model Reasoning. Chenzhi Hu, Qinzhe Hu, Yuhang Xu, Junyi Chen, Ruijie Wang, Shengzhong Liu, Jianxin Li, Fan Wu, Guihai Chen. Arxiv 2026.

Draft-Thinking: Learning Efficient Reasoning in Long Chain-of-Thought LLMs. Jie Cao, Tianwei Lin, Zhenxuan Fan, Bo Yuan, Ziyuan Zhao, Rolan Yan, Wenqiao Zhang, Siliang Tang. Arxiv 2026.

Efficient Reasoning with Balanced Thinking. Yulin Li, Tengyao Tu, Li Ding, Junjie Wang, Huiling Zhen, Yixin Chen, Yong Li, Zhuotao Tian. Arxiv 2026.

CreDes: Causal Reasoning Enhancement and Dual-End Searching for Solving Long-Range Reasoning Problems using LLMs. Kangsheng Wang, Xiao Zhang, Hao Liu, Songde Han, Huimin Ma, Tianyu Hu. Arxiv 2024.

System 2 Attention (is something you might need too). Jason Weston, Sainbayar Sukhbaatar. Arxiv 2023.

SLPO: Scaling Latent Reasoning via a Surrogate Policy. Runyang You, Zhiyuan Liu, Yongqi Li, Wenjie Li. Arxiv 2026.

HybridThinker: Efficient Chain-of-Thought Reasoning via Compressed Memory and Transient Thought Steps. Xin Liu, Runsong Zhao, Xinyu Liu, Junhao Ruan, Pengcheng Huang, Shichao Dong, Chunyang Xiao, Chenglong Wang, Changliang Li, Jingbo Zhu, Tong Xiao. Arxiv 2026.

Nice Fold or Hero Call: Learning Budget-Efficient Thinking for Adaptive Reasoning. Zhaomeng Zhou, Lan Zhang, Junyang Wang, Mu Yuan, Junda Lin. Arxiv 2026.

13.2 Policy / Reward Optimization for Long Reasoning

OpenRFT: Adapting Reasoning Foundation Model for Domain-specific Tasks with Reinforcement Fine-Tuning. Yuxiang Zhang, Yuqi Yang, Jiangming Shu, Yuhang Wang, Jinlin Xiao, Jitao Sang. Arxiv 2024.

What's Behind PPO's Collapse in Long-CoT? Value Optimization Holds the Secret. Yufeng Yuan, Yu Yue, Ruofei Zhu, Tiantian Fan, Lin Yan. Arxiv 2025.

L1: Controlling How Long A Reasoning Model Thinks With Reinforcement Learning. Pranjal Aggarwal, Sean Welleck. Arxiv 2025.

Light-R1: Curriculum SFT, DPO and RL for Long COT from Scratch and Beyond. Liang Wen, Yunke Cai, Fenrui Xiao, Xin He, Qi An, Zhenyu Duan, Yimin Du, Junchen Liu, Lifu Tang, Xiaowei Lv, Haosheng Zou, Yongchao Deng, Shousheng Jia, Xiangzheng Zhang. Arxiv 2025.

SimpleRL-Zoo: Investigating and Taming Zero Reinforcement Learning for Open Base Models in the Wild. Weihao Zeng, Yuzhen Huang, Qian Liu, Wei Liu, Keqing He, Zejun Ma, Junxian He. Arxiv 2025.

ReTool: Reinforcement Learning for Strategic Tool Use in LLMs. Jiazhan Feng, Shijue Huang, Xingwei Qu, Ge Zhang, Yujia Qin, Baoquan Zhong, Chengquan Jiang, Jinxin Chi, Wanjun Zhong. Arxiv 2025.

AdaR1: From Long-CoT to Hybrid-CoT via Bi-Level Adaptive Reasoning Optimization. Haotian Luo, Haiying He, Yibo Wang, Jinluan Yang, Rui Liu, Naiqiang Tan, Xiaochun Cao, Dacheng Tao, Li Shen. Arxiv 2025.

RM-R1: Reward Modeling as Reasoning. Xiusi Chen, Gaotang Li, Ziqi Wang, Bowen Jin, Cheng Qian, Yu Wang, Hongru Wang, Yu Zhang, Denghui Zhang, Tong Zhang, Hanghang Tong, Heng Ji. Arxiv 2025.

Think on your Feet: Adaptive Thinking via Reinforcement Learning for Social Agents. Minzheng Wang, Yongbin Li, Haobo Wang, Xinghua Zhang, Nan Xu, Bingli Wu, Fei Huang, Haiyang Yu, Wenji Mao. Arxiv 2025.

Reinforcement Learning vs. Distillation: Understanding Accuracy and Capability in LLM Reasoning. Minwu Kim, Anubhav Shrestha, Safal Shrestha, Aadim Nepal, Keith Ross. Arxiv 2025.

QwenLong-L1: Towards Long-Context Large Reasoning Models with Reinforcement Learning. Fanqi Wan, Weizhou Shen, Shengyi Liao, Yingcheng Shi, Chenliang Li, Ziyi Yang, Ji Zhang, Fei Huang, Jingren Zhou, Ming Yan. Arxiv 2025.

Walk Before You Run! Concise LLM Reasoning via Reinforcement Learning. Mingyang Song, Mao Zheng. Arxiv 2025.

Thinking Fast and Right: Balancing Accuracy and Reasoning Length with Adaptive Rewards. Jinyan Su, Claire Cardie. Arxiv 2025.

Just Enough Thinking: Efficient Reasoning with Adaptive Length Penalties Reinforcement Learning. Violet Xiang, Chase Blagden, Rafael Rafailov, Nathan Lile, Sang Truong, Chelsea Finn, Nick Haber. Arxiv 2025.

AdapThink: Adaptive Thinking Preferences for Reasoning Language Model. Xu Wan, Wei Wang, Wenyue Xu, Wotao Yin, Jie Song, Mingyang Sun. Arxiv 2025.

OctoThinker: Mid-training Incentivizes Reinforcement Learning Scaling. Zengzhi Wang, Fan Zhou, Xuefeng Li, Pengfei Liu. Arxiv 2025.

LAPO: Internalizing Reasoning Efficiency via Length-Adaptive Policy Optimization. Xingyu Wu, Yuchen Yan, Shangke Lyu, Linjuan Wu, Yiwen Qiu, Yongliang Shen, Weiming Lu, Jian Shao, Jun Xiao, Yueting Zhuang. Arxiv 2025.

Sample More to Think Less: Group Filtered Policy Optimization for Concise Reasoning. Vaishnavi Shrivastava, Ahmed Awadallah, Vidhisha Balachandran, Shivam Garg, Harkirat Behl, Dimitris Papailiopoulos. Arxiv 2025.

SSPO: Self-traced Step-wise Preference Optimization for Process Supervision and Reasoning Compression. Yuyang Xu, Yi Cheng, Haochao Ying, Zhuoyun Du, Renjun Hu, Xing Shi, Wei Lin, Jian Wu. Arxiv 2025.

Hybrid Latent Reasoning via Reinforcement Learning. Zhenrui Yue, Bowen Jin, Huimin Zeng, Honglei Zhuang, Zhen Qin, Jinsung Yoon, Lanyu Shang, Jiawei Han, Dong Wang. Arxiv 2025.

Learn to Reason Efficiently with Adaptive Length-based Reward Shaping. Wei Liu, Ruochen Zhou, Yiyun Deng, Yuzhen Huang, Junteng Liu, Yuntian Deng, Yizhe Zhang, Junxian He. Arxiv 2025.

Hierarchical Budget Policy Optimization for Adaptive Reasoning. Shangke Lyu, Linjuan Wu, Yuchen Yan, Xingyu Wu, Hao Li, Yongliang Shen, Peisheng Jiang, Weiming Lu, Jun Xiao, Yueting Zhuang. Arxiv 2025.

Train Long, Think Short: Curriculum Learning for Efficient Reasoning. Hasan Abed Al Kader Hammoud, Kumail Alhamoud, Abed Hammoud, Elie Bou-Zeid, Marzyeh Ghassemi, Bernard Ghanem. Arxiv 2025.

ThinkPrune: Pruning Long Chain-of-Thought of LLMs via Reinforcement Learning. Bairu Hou, Yang Zhang, Jiabao Ji, Yujian Liu, Kaizhi Qian, Jacob Andreas, Shiyu Chang. Arxiv 2025.

Batched Contextual Reinforcement: A Task-Scaling Law for Efficient Reasoning. Bangji Yang, Hongbo Ma, Jiajun Fan, Ge Liu. Arxiv 2026.

AdaptR1: Reinforcement Learning Based Adaptive Interleaved Thinking in Multi-hop Question Answering. Yuxin Wang, Jiahao Lu, Qifeng Wu, Shicheng Fang, Chuanyuan Tan, Yining Zheng, Xuanjing Huang, Xipeng Qiu. Arxiv 2026.

Sparrow: Sparse Rollout for Stable and Efficient Long-context RL of Large Language Models. Yang Zhou, Ranajoy Sadhukhan, Zhaofeng Sun, Zhuoming Chen, Souvik Kundu, Saket Dingliwal, Sai Muralidhar Jayanthi, Aram Galstyan, Haizhong Zheng, Beidi Chen. Arxiv 2026.

LLMZero: Discovering Adaptive Training Strategies for RL Post-Training via LLM Agents. Haoyang Fang, Wei Zhu, Boran Han, Alex Zhang, Zhenyu Pan, Shuo Yang, Shuai Zhang, Jiading Gai, Peng Tang, Cuixiong Hu, Xuan Zhu, Huzefa Rangwala, George Karypis, Bernie Wang. Arxiv 2026.

13.3 Test-time Scaling

Leveraging Constrained Monte Carlo Tree Search to Generate Reliable Long Chain-of-Thought for Mathematical Reasoning. Qingwen Lin, Boyan Xu, Zijian Li, Zhifeng Hao, Keli Zhang, Ruichu Cai. Arxiv 2025.

Revisiting the Test-Time Scaling of o1-like Models: Do they Truly Possess Test-Time Scaling Capabilities?. Zhiyuan Zeng, Qinyuan Cheng, Zhangyue Yin, Yunhua Zhou, Xipeng Qiu. Arxiv 2025.

Process Reward Models That Think. Muhammad Khalifa, Rishabh Agarwal, Lajanugen Logeswaran, Jaekyeom Kim, Hao Peng, Moontae Lee, Honglak Lee, Lu Wang. Arxiv 2025.

Does Thinking More always Help? Understanding Test-Time Scaling in Reasoning Models. Soumya Suvra Ghosal, Souradip Chakraborty, Avinash Reddy, Yifu Lu, Mengdi Wang, Dinesh Manocha, Furong Huang, Mohammad Ghavamzadeh, Amrit Singh Bedi. Arxiv 2025.

Kinetics: Rethinking Test-Time Scaling Laws. Ranajoy Sadhukhan, Zhuoming Chen, Haizhong Zheng, Yang Zhou, Emma Strubell, Beidi Chen. Arxiv 2025.

ParaThinker: Native Parallel Thinking as a New Paradigm to Scale LLM Test-time Compute. Hao Wen, Yifan Su, Feifei Zhang, Yunxin Liu, Yunhao Liu, Ya-Qin Zhang, Yuanchun Li. Arxiv 2025.

Scaling Reasoning Tokens via RL and Parallel Thinking: Evidence From Competitive Programming. Qianfan Zhang, Tianyu Guo, Xuandi Ren, Jiale Chen, Ming Ding, Ran Xin, Xia Xiao. Arxiv 2026.

13.4 Latent & Multimodal Reasoning

Language Models are Hidden Reasoners: Unlocking Latent Reasoning Capabilities via Self-Rewarding. Haolin Chen, Yihao Feng, Zuxin Liu, Weiran Yao, Akshara Prabhakar, Shelby Heinecke, Ricky Ho, Phil Mui, Silvio Savarese, Caiming Xiong, Huan Wang. Arxiv 2024.        

Training Large Language Models to Reason in a Continuous Latent Space. Shibo Hao, Sainbayar Sukhbaatar, DiJia Su, Xian Li, Zhiting Hu, Jason Weston, Yuandong Tian. Arxiv 2024.        

Deliberation in Latent Space via Differentiable Cache Augmentation. Luyang Liu, Jonas Pfeiffer, Jiaxing Wu, Jun Xie, Arthur Szlam. Arxiv 2024.

Compressed Chain of Thought: Efficient Reasoning Through Dense Representations. Jeffrey Cheng, Benjamin Van Durme. Arxiv 2024.

Scaling up Test-Time Compute with Latent Reasoning: A Recurrent Depth Approach. Jonas Geiping, Sean McLeish, Neel Jain, John Kirchenbauer, Siddharth Singh, Brian R. Bartoldson, Bhavya Kailkhura, Abhinav Bhatele, Tom Goldstein. Arxiv 2025.        

Reasoning with Latent Thoughts: On the Power of Looped Transformers. Nikunj Saunshi, Nishanth Dikkala, Zhiyuan Li, Sanjiv Kumar, Sashank J. Reddi. Arxiv 2025.

Human Preferences in Large Language Model Latent Space: A Technical Analysis on the Reliability of Synthetic Data in Voting Outcome Prediction. Sarah Ball, Simeon Allmendinger, Frauke Kreuter, Niklas Kühl. Arxiv 2025.

CODI: Compressing Chain-of-Thought into Continuous Space via Self-Distillation. Zhenyi Shen, Hanqi Yan, Linhai Zhang, Zhanghao Hu, Yali Du, Yulan He. Arxiv 2025.

LLM Pretraining with Continuous Concepts. Jihoon Tack, Jack Lanchantin, Jane Yu, Andrew Cohen, Ilia Kulikov, Janice Lan, Shibo Hao, Yuandong Tian, Jason Weston, Xian Li. Arxiv 2025.        

Soft Thinking: Unlocking the Reasoning Potential of LLMs in Continuous Concept Space. Zhen Zhang, Xuehai He, Weixiang Yan, Ao Shen, Chenyang Zhao, Shuohang Wang, Yelong Shen, Xin Eric Wang. Arxiv 2025.

Mitigating Visual Forgetting via Take-along Visual Conditioning for Multi-modal Long CoT Reasoning. Hai-Long Sun, Zhun Sun, Houwen Peng, Han-Jia Ye. Arxiv 2025.

LongPerceptualThoughts: Distilling System-2 Reasoning for System-1 Perception. Yuan-Hong Liao, Sven Elflein, Liu He, Laura Leal-Taixé, Yejin Choi, Sanja Fidler, David Acuna. Arxiv 2025.

Self-Prophetic Decoding to Unlock Visual Search in LVLMs. Zhendong He, Qiyuan Dai, Guanbin Li, Liang Lin, Sibei Yang. ICML 2026.

Attention-guided Fine-tuning of Multimodal Large Language Models Improves Chain-of-Thought Reasoning. Sanchit Sinha, Guangzhi Xiong, Bohan Liu, Zhenghao He, Aidong Zhang. Arxiv 2026.

Demystifying Hidden-State Recurrence: Switchable Latent Reasoning with On-Policy Reinforcement Learning. Jiayu Yang, Chao Chen, Shengen Wu, Yinhong Liu, Yuxuan Fan, Lujundong Li, Songning Lai, Chengwei Qin, Zhijiang Guo. Arxiv 2026.

CARE: Competence-Aware Reward Shaping for Adaptive Reasoning Length in Video-MLLMs. Chengwen Liu, Hao Peng, Jisheng Dang, Hong Peng, Bin Hu, Tat-Seng Chua. Arxiv 2026.

CoLT: Teaching Multi-Modal Models to Think with Chain of Latent Thoughts. Lianyu Hu, Shengqian Qin, Zeqin Liao, Qing Guo, Liang Wan, Wei Feng, Yang Liu. ECCV 2026.

TARPO: Token-Wise Latent-Explicit Reasoning via Action-Routing Policy Optimization. Liting Zhang, Shiwan Zhao, Xuyang Zhao, Zichen Xu, Jianye Wang, Qicheng Li. Arxiv 2026.

13.5 Long-CoT Training, Distillation & Analysis

When More is Less: Understanding Chain-of-Thought Length in LLMs. Yuyang Wu, Yifei Wang, Tianqi Du, Stefanie Jegelka, Yisen Wang. Arxiv 2025.

LLMs Can Easily Learn to Reason from Demonstrations Structure, not content, is what matters!. Dacheng Li, Shiyi Cao, Tyler Griggs, Shu Liu, Xiangxi Mo, Shishir G. Patil, Matei Zaharia, Joseph E. Gonzalez, Ion Stoica. Arxiv 2025.

Monte Carlo Tree Diffusion for System 2 Planning. Jaesik Yoon, Hyeonseo Cho, Doojin Baek, Yoshua Bengio, Sungjin Ahn. Arxiv 2025.

Enhancing Auto-regressive Chain-of-Thought through Loop-Aligned Reasoning. Qifan Yu, Zhenyu He, Sijie Li, Xun Zhou, Jun Zhang, Jingjing Xu, Di He. Arxiv 2025.

DRT: Deep Reasoning Translation via Long Chain-of-Thought. Jiaan Wang, Fandong Meng, Yunlong Liang, Jie Zhou. Arxiv 2024.

O1 Replication Journey -- Part 2: Surpassing O1-preview through Simple Distillation, Big Progress or Bitter Lesson?. Zhen Huang, Haoyang Zou, Xuefeng Li, Yixiu Liu, Yuxiang Zheng, Ethan Chern, Shijie Xia, Yiwei Qin, Weizhe Yuan, Pengfei Liu. Arxiv 2024.

Dynamic Chain-of-Thought: Towards Adaptive Deep Reasoning. Libo Wang. Arxiv 2025.

SafeChain: Safety of Language Models with Long Chain-of-Thought Reasoning Capabilities. Fengqing Jiang, Zhangchen Xu, Yuetai Li, Luyao Niu, Zhen Xiang, Bo Li, Bill Yuchen Lin, Radha Poovendran. Arxiv 2025.

Towards Thinking-Optimal Scaling of Test-Time Compute for LLM Reasoning. Wenkai Yang, Shuming Ma, Yankai Lin, Furu Wei. Arxiv 2025.

Towards Widening The Distillation Bottleneck for Reasoning Models. Huifeng Yin, Yu Zhao, Minghao Wu, Xuanfan Ni, Bo Zeng, Hao Wang, Tianqi Shi, Liangying Shao, Chenyang Lyu, Longyue Wang, Weihua Luo, Kaifu Zhang. Arxiv 2025.

MA-LoT: Multi-Agent Lean-based Long Chain-of-Thought Reasoning enhances Formal Theorem Proving. Ruida Wang, Rui Pan, Yuxin Li, Jipeng Zhang, Yizhen Jia, Shizhe Diao, Renjie Pi, Junjie Hu, Tong Zhang. Arxiv 2025.

START: Self-taught Reasoner with Tools. Chengpeng Li, Mingfeng Xue, Zhenru Zhang, Jiaxi Yang, Beichen Zhang, Xiang Wang, Bowen Yu, Binyuan Hui, Junyang Lin, Dayiheng Liu. Arxiv 2025.

InftyThink: Breaking the Length Limits of Long-Context Reasoning in Large Language Models. Yuchen Yan, Yongliang Shen, Yang Liu, Jin Jiang, Mengdi Zhang, Jian Shao, Yueting Zhuang. Arxiv 2025.

Attention Reveals More Than Tokens: Training-Free Long-Context Reasoning with Attention-guided Retrieval. Yuwei Zhang, Jayanth Srinivasa, Gaowen Liu, Jingbo Shang. Arxiv 2025.

"Well, Keep Thinking": Enhancing LLM Reasoning with Adaptive Injection Decoding. Hyunbin Jin, Je Won Yeom, Seunghyun Bae, Taesup Kim. Arxiv 2025.

Unlocking General Long Chain-of-Thought Reasoning Capabilities of Large Language Models via Representation Engineering. Xinyu Tang, Xiaolei Wang, Zhihao Lv, Yingqian Min, Wayne Xin Zhao, Binbin Hu, Ziqi Liu, Zhiqiang Zhang. Arxiv 2025.

Large Reasoning Models in Agent Scenarios: Exploring the Necessity of Reasoning Capabilities. Xueyang Zhou, Guiyao Tie, Guowen Zhang, Weidong Wang, Zhigang Zuo, Di Wu, Duanfeng Chu, Pan Zhou, Lichao Sun, Neil Zhenqiang Gong. Arxiv 2025.

Long Is More Important Than Difficult for Training Reasoning Models. Si Shen, Fei Huang, Zhixiao Zhao, Chang Liu, Tiansheng Zheng, Danhao Zhu. Arxiv 2025.

TwT: Thinking without Tokens by Habitual Reasoning Distillation with Multi-Teachers' Guidance. Jingxian Xu, Mengyu Zhou, Weichang Liu, Hanbing Liu, Shi Han, Dongmei Zhang. Arxiv 2025.

SKIntern: Internalizing Symbolic Knowledge for Distilling Better CoT Capabilities into Small Language Models. Huanxuan Liao, Shizhu He, Yupu Hao, Xiang Li, Yuanzhe Zhang, Jun Zhao, Kang Liu. COLING 2025.

Amplify Adjacent Token Differences: Enhancing Long Chain-of-Thought Reasoning with Shift-FFN. Yao Xu, Mingyu Xu, Fangyu Lei, Wangtao Sun, Xiangrong Zeng, Bingning Wang, Guang Liu, Shizhu He, Jun Zhao, Kang Liu. Arxiv 2025. ![GitHub Repo stars](https://img.shields.io/github/stars/Tongyi-Zhiwen/Shift-FFN

Demystifying Reasoning Dynamics with Mutual Information: Thinking Tokens are Information Peaks in LLM Reasoning. Chen Qian, Dongrui Liu, Haochen Wen, Zhen Bai, Yong Liu, Jing Shao. Arxiv 2025.

Through the Valley: Path to Effective Long CoT Training for Small Language Models. Renjie Luo, Jiaxi Li, Chen Huang, Wei Lu. Arxiv 2025.

Wait, We Don't Need to "Wait"! Removing Thinking Tokens Improves Reasoning Efficiency. Chenlong Wang, Yuanning Feng, Dongping Chen, Zhaoyang Chu, Ranjay Krishna, Tianyi Zhou. Arxiv 2025.

CoT-Valve: Length-Compressible Chain-of-Thought Tuning. Xinyin Ma, Guangnian Wan, Runpeng Yu, Gongfan Fang, Xinchao Wang. Arxiv 2025.

DRP: Distilled Reasoning Pruning with Skill-aware Step Decomposition for Efficient Large Reasoning Models. Yuxuan Jiang, Dawei Li, Frank Ferraro. Arxiv 2025.

Between Underthinking and Overthinking: An Empirical Study of Reasoning Length and correctness in LLMs. Jinyan Su, Jennifer Healey, Preslav Nakov, Claire Cardie. Arxiv 2025.

Do NOT Think That Much for 2+3=? On the Overthinking of o1-Like LLMs. Xingyu Chen, Jiahao Xu, Tian Liang, Zhiwei He, Jianhui Pang, Dian Yu, Linfeng Song, Qiuzhi Liu, Mengfei Zhou, Zhuosheng Zhang, Rui Wang, Zhaopeng Tu, Haitao Mi, Dong Yu. Arxiv 2024.

Thinking Slow, Fast: Scaling Inference Compute with Distilled Reasoners. Daniele Paliotta, Junxiong Wang, Matteo Pagliardini, Kevin Y. Li, Aviv Bick, J. Zico Kolter, Albert Gu, François Fleuret, Tri Dao. Arxiv 2025.

IS-CoT: Breaking the Long-form Generation Collapse via Interleaved Structural Thinking. Zechen Sun, Yuyang Sun, Zecheng Tang, Juntao Li, Wenpeng Hu, Wenliang Chen, Zhunchen Luo, Guotong Geng, Min Zhang. Arxiv 2026.

BOLT: Bootstrap Long Chain-of-Thought in Language Models without Distillation. Bo Pang, Hanze Dong, Jiacheng Xu, Silvio Savarese, Yingbo Zhou, Caiming Xiong. Arxiv 2025.

Demystifying Long Chain-of-Thought Reasoning in LLMs. Edward Yeo, Yuxuan Tong, Morry Niu, Graham Neubig, Xiang Yue. Arxiv 2025.

Dissecting Long Reasoning Models: An Empirical Study. Yongyu Mu, Jiali Zeng, Bei Li, Xinyan Guan, Fandong Meng, Jie Zhou, Tong Xiao, Jingbo Zhu. Arxiv 2025.

Chain-of-Thought Matters: Improving Long-Context Language Models with Reasoning Path Supervision. Dawei Zhu, Xiyu Wei, Guangxiang Zhao, Wenhao Wu, Haosheng Zou, Junfeng Ran, Xun Wang, Lin Sun, Xiangzheng Zhang, Sujian Li. Arxiv 2025.

14. Long Video & Image
14.1 Offline Long Video Understanding

VideoTree: Adaptive Tree-based Video Representation for LLM Reasoning on Long Videos. Ziyang Wang, Shoubin Yu, Elias Stengel-Eskin, Jaehong Yoon, Feng Cheng, Gedas Bertasius, Mohit Bansal. Arxiv 2024.

Investigating Video Reasoning Capability of Large Language Models with Tropes in Movies. Hung-Ting Su, Chun-Tong Chao, Ya-Ching Hsu, Xudong Lin, Yulei Niu, Hung-Yi Lee, Winston H. Hsu. Arxiv 2024.
       

Towards Event-oriented Long Video Understanding. Yifan Du, Kun Zhou, Yuqi Huo, Yifan Li, Wayne Xin Zhao, Haoyu Lu, Zijia Zhao, Bingning Wang, Weipeng Chen, Ji-Rong Wen. Arxiv 2024.

An End-to-End Speech Summarization Using Large Language Model. Hengchao Shang, Zongyao Li, Jiaxin Guo, Shaojun Li, Zhiqiang Rao, Yuanchang Luo, Daimeng Wei, Hao Yang. Arxiv 2024.

OmChat: A Recipe to Train Multimodal Language Models with Strong Long Context and Video Understanding. Tiancheng Zhao, Qianqian Zhang, Kyusong Lee, Peng Liu, Lu Zhang, Chunxin Fang, Jiajia Liao, Kelei Jiang, Yibo Ma, Ruochen Xu. Arxiv 2024.

mPLUG-Owl3: Towards Long Image-Sequence Understanding in Multi-Modal Large Language Models. Jiabo Ye, Haiyang Xu, Haowei Liu, Anwen Hu, Ming Yan, Qi Qian, Ji Zhang, Fei Huang, Jingren Zhou. Arxiv 2024.

LongVILA: Scaling Long-Context Visual Language Models for Long Videos. Fuzhao Xue, Yukang Chen, Dacheng Li, Qinghao Hu, Ligeng Zhu, Xiuyu Li, Yunhao Fang, Haotian Tang, Shang Yang, Zhijian Liu, Ethan He, Hongxu Yin, Pavlo Molchanov, Jan Kautz, Linxi Fan, Yuke Zhu, Yao Lu, Song Han. Arxiv 2024.

Bridging Episodes and Semantics: A Novel Framework for Long-Form Video Understanding. Gueter Josmy Faure, Jia-Fong Yeh, Min-Hung Chen, Hung-Ting Su, Winston H. Hsu, Shang-Hong Lai. ECCV 2024 Workshop.
       

VideoLLaMB: Long-context Video Understanding with Recurrent Memory Bridges. Yuxuan Wang, Cihang Xie, Yang Liu, Zilong Zheng. Arxiv 2024.
       

Longer is (Not Necessarily) Stronger: Punctuated Long-Sequence Training for Enhanced Speech Recognition and Translation. Nithin Rao Koluguri, Travis Bartley, Hainan Xu, Oleksii Hrinchuk, Jagadeesh Balam, Boris Ginsburg, Georg Kucsko. Arxiv 2024.

LongLLaVA: Scaling Multi-modal LLMs to 1000 Images Efficiently via Hybrid Architecture. Xidong Wang, Dingjie Song, Shunian Chen, Chen Zhang, Benyou Wang. Arxiv 2024.

VideoCLIP-XL: Advancing Long Description Understanding for Video CLIP Models. Jiapeng Wang, Chengyu Wang, Kunzhe Huang, Jun Huang, Lianwen Jin. Arxiv 2024.

Rethinking Visual Dependency in Long-Context Reasoning for Large Vision-Language Models. Yucheng Zhou, Zhi Rao, Jun Wan, Jianbing Shen. Arxiv 2024.

LLM2CLIP: Powerful Language Model Unlock Richer Visual Representation. Weiquan Huang, Aoqi Wu, Yifan Yang, Xufang Luo, Yuqing Yang, Liang Hu, Qi Dai, Xiyang Dai, Dongdong Chen, Chong Luo, Lili Qiu. NeurIPS 2024.

ReVisionLLM: Recursive Vision-Language Model for Temporal Grounding in Hour-Long Videos. Tanveer Hannan, Md Mohaiminul Islam, Jindong Gu, Thomas Seidl, Gedas Bertasius. Arxiv 2024.

T2Vid: Translating Long Text into Multi-Image is the Catalyst for Video-LLMs. Shukang Yin, Chaoyou Fu, Sirui Zhao, Yunhang Shen, Chunjiang Ge, Yan Yang, Zuwei Long, Yuhan Dai, Tong Xu, Xing Sun, Ran He, Caifeng Shan, Enhong Chen. Arxiv 2024.

ReTaKe: Reducing Temporal and Knowledge Redundancy for Long Video Understanding. Xiao Wang, Qingyi Si, Jianlong Wu, Shiyu Zhu, Li Cao, Liqiang Nie. Arxiv 2024.

LLaVA-Mini: Efficient Image and Video Large Multimodal Models with One Vision Token. Shaolei Zhang, Qingkai Fang, Zhe Yang, Yang Feng. Arxiv 2024.

Temporal Preference Optimization for Long-Form Video Understanding. Rui Li, Xiaohan Wang, Yuhui Zhang, Zeyu Wang, Serena Yeung-Levy. Arxiv 2025.
       

MALT Diffusion: Memory-Augmented Latent Transformers for Any-Length Video Generation. Sihyun Yu, Meera Hahn, Dan Kondratyuk, Jinwoo Shin, Agrim Gupta, José Lezama, Irfan Essa, David Ross, Jonathan Huang. Arxiv 2025.

VideoRoPE: What Makes for Good Video Rotary Position Embedding?. Xilin Wei, Xiaoran Liu, Yuhang Zang, Xiaoyi Dong, Pan Zhang, Yuhang Cao, Jian Tong, Haodong Duan, Qipeng Guo, Jiaqi Wang, Xipeng Qiu, Dahua Lin. Arxiv 2025.

AdaReTaKe: Adaptive Redundancy Reduction to Perceive Longer for Video-language Understanding. Xiao Wang, Qingyi Si, Jianlong Wu, Shiyu Zhu, Li Cao, Liqiang Nie. Arxiv 2025.

Atlas: Multi-Scale Attention Improves Long Context Image Modeling. Kumar Krishna Agrawal, Long Lian, Longchao Liu, Natalia Harguindeguy, Boyi Li, Alexander Bick, Maggie Chung, Trevor Darrell, Adam Yala. Arxiv 2025.

Multimodal Long Video Modeling Based on Temporal Dynamic Context. Haoran Hao, Jiaming Han, Yiyuan Zhang, Xiangyu Yue. Arxiv 2025.

Free-MoRef: Instantly Multiplexing Context Perception Capabilities of Video-MLLMs within Single Inference. Kuo Wang, Quanlong Zheng, Junlin Xie, Yanhao Zhang, Jinguo Luo, Haonan Lu, Liang Lin, Fan Zhou, Guanbin Li. ICCV 2025.

E-VRAG: Enhancing Long Video Understanding with Resource-Efficient Retrieval Augmented Generation. Zeyu Xu, Junkang Zhang, Qiang Wang, Yi Liu. Arxiv 2025.

TSPO: Temporal Sampling Policy Optimization for Long-form Video Language Understanding. Canhui Tang, Zifan Han, Hongbo Sun, Sanping Zhou, Xuchong Zhang, Xin Wei, Ye Yuan, Huayu Zhang, Jinglin Xu, Hao Sun. Arxiv 2025.

Thinking With Videos: Multimodal Tool-Augmented Reinforcement Learning for Long Video Reasoning. Haoji Zhang, Xin Gu, Jiawen Li, Chixiang Ma, Sule Bai, Chubin Zhang, Bowen Zhang, Zhichao Zhou, Dongliang He, Yansong Tang. Arxiv 2025.

DynImg: Key Frames with Visual Prompts are Good Representation for Multi-Modal Video Understanding. Xiaoyi Bao, Chenwei Xie, Hao Tang, Tingyu Weng, Xiaofeng Wang, Yun Zheng, Xingang Wang. ICCV 2025.

Growing a Twig to Accelerate Large Vision-Language Models. Zhenwei Shao, Mingyang Wang, Zhou Yu, Wenwen Pan, Yan Yang, Tao Wei, Hongyuan Zhang, Ning Mao, Wei Chen, Jun Yu. ICCV 2025.

Episodic Memory Representation for Long-form Video Understanding. Yun Wang, Long Zhang, Jingren Liu, Jiaqi Yan, Zhanjie Zhang, Jiahao Zheng, Xun Yang, Dapeng Wu, Xiangyu Chen, Xuelong Li. Arxiv 2025.

MMTok: Multimodal Coverage Maximization for Efficient Inference of VLMs. Sixun Dong, Juhua Hu, Mian Zhang, Ming Yin, Yanjie Fu, Qi Qian. Arxiv 2025.

Video-MTR: Reinforced Multi-Turn Reasoning for Long Video Understanding. Yuan Xie, Tianshui Chen, Zheng Ge, Lionel Ni. Arxiv 2025.

MMG-Vid: Maximizing Marginal Gains at Segment-level and Token-level for Efficient Video LLMs. Junpeng Ma, Qizhe Zhang, Ming Lu, Zhibin Wang, Qiang Zhou, Jun Song, Shanghang Zhang. Arxiv 2025.

Video-LLMs with Temporal Visual Screening. Zheyu Fan, Jiateng Liu, Yuji Zhang, Zihan Wang, Yi R. (May) Fung, Manling Li, Heng Ji. Arxiv 2025.

Variation-aware Vision Token Dropping for Faster Large Vision-Language Models. Junjie Chen, Xuyang Liu, Zichen Wen, Yiyu Wang, Siteng Huang, Honggang Chen. Arxiv 2025.

Dense Video Understanding with Gated Residual Tokenization. Haichao Zhang, Wenhao Chai, Shwai He, Ang Li, Yun Fu. Arxiv 2025.

Eye Gaze Tells You Where to Compute: Gaze-Driven Efficient VLMs. Qinyu Chen, Jiawen Qi. Arxiv 2025.

FameMind: Frame-Interleaved Video Reasoning via Reinforcement Learning. Haonan Ge, Yiwei Wang, Kai-Wei Chang, Hang Wu, Yujun Cai. Arxiv 2025.

SPIKE-RL: Video-LLMs meet Bayesian Surprise. Sahithya Ravi, Aditya Chinchure, Raymond T. Ng, Leonid Sigal, Vered Shwartz. Arxiv 2025.

VTPerception-R1: Enhancing Multimodal Reasoning via Explicit Visual and Textual Perceptual Grounding. Yizhuo Ding, Mingkang Chen, Zhibang Feng, Tong Xiao, Wanying Qu, Wenqi Shao, Yanwei Fu. Arxiv 2025.

LOVE-R1: Advancing Long Video Understanding with an Adaptive Zoom-in Mechanism via Multi-Step Reasoning. Shenghao Fu, Qize Yang, Yuan-Ming Li, Xihan Wei, Xiaohua Xie, Wei-Shi Zheng. Arxiv 2025.

Video Panels for Long Video Understanding. Lars Doorenbos, Federico Spurio, Juergen Gall. Arxiv 2025.

Video-in-the-Loop: Span-Grounded Long Video QA with Interleaved Reasoning. Chendong Wang, Donglin Bai, Yifan Yang, Xiao Jin, Anlan Zhang, Rui Wang, Shiqi Jiang, Yuqing Yang, Hao Wu, Qi Dai, Chong Luo, Ting Cao, Lili Qiu, Suman Banerjee. Arxiv 2025.

When Thinking Drifts: Evidential Grounding for Robust Video Reasoning. Mi Luo, Zihui Xue, Alex Dimakis, Kristen Grauman. Arxiv 2025.

VisiPruner: Decoding Discontinuous Cross-Modal Dynamics for Efficient Multimodal LLMs. Yingqi Fan, Anhao Zhao, Jinlan Fu, Junlong Tong, Hui Su, Yijie Pan, Wei Zhang, Xiaoyu Shen. EMNLP 2025.

SeViCES: Unifying Semantic-Visual Evidence Consensus for Long Video Understanding. Yuan Sheng, Yanbin Hao, Chenxu Li, Shuo Wang, Xiangnan He. Arxiv 2025.

TimeViper: A Hybrid Mamba-Transformer Vision-Language Model for Efficient Long Video Understanding. Boshen Xu, Zihan Xiao, Jiaze Li, Jianzhong Ju, Zhenbo Luo, Jian Luan, Qin Jin. Arxiv 2025.

Test-Time Temporal Sampling for Efficient MLLM Video Understanding. Kaibin Wang, Mingbao Lin. Arxiv 2025.

AdaptVision: Efficient Vision-Language Models via Adaptive Visual Acquisition. Zichuan Lin, Yicheng Liu, Yang Yang, Lvfang Tao, Deheng Ye. Arxiv 2025.

Zoom-Zero: Reinforced Coarse-to-Fine Video Understanding via Temporal Zoom-in. Xiaoqian Shen, Min-Hung Chen, Yu-Chiang Frank Wang, Mohamed Elhoseiny, Ryo Hachiuma. Arxiv 2025.

TimeLens: Rethinking Video Temporal Grounding with Multimodal LLMs. Jun Zhang, Teng Wang, Yuying Ge, Yixiao Ge, Xinhao Li, Ying Shan, Limin Wang. Arxiv 2025.

MMViR: A Multi-Modal and Multi-Granularity Representation for Long-range Video Understanding. Zizhong Li, Haopeng Zhang, Jiawei Zhang. Arxiv 2026.

See More, Store Less: Memory-Efficient Resolution for Video Moment Retrieval. Mingyu Jeon, Sungjin Han, Jinkwon Hwang, Minchol Kwon, Jonghee Kim, Junyeong Kim. Arxiv 2026.

VideoAuto-R1: Video Auto Reasoning via Thinking Once, Answering Twice. Shuming Liu, Mingchen Zhuge, Changsheng Zhao, Jun Chen, Lemeng Wu, Zechun Liu, Chenchen Zhu, Zhipeng Cai, Chong Zhou, Haozhe Liu, Ernie Chang, Saksham Suri, Hongyu Xu, Qi Qian, Wei Wen, Balakrishnan Varadarajan, Zhuang Liu, Hu Xu, Florian Bordes, Raghuraman Krishnamoorthi, Bernard Ghanem, Vikas Chandra, Yunyang Xiong. Arxiv 2026.

Molmo2: Open Weights and Data for Vision-Language Models with Video Understanding and Grounding. Christopher Clark, Jieyu Zhang, Zixian Ma, Jae Sung Park, Mohammadreza Salehi, Rohun Tripathi, Sangho Lee, Zhongzheng Ren, Chris Dongjoo Kim, Yinuo Yang, Vincent Shao, Yue Yang, Weikai Huang, Ziqi Gao, Taira Anderson, Jianrui Zhang, Jitesh Jain, George Stoica, Winson Han, Ali Farhadi, Ranjay Krishna. Arxiv 2026.

VideoARM: Agentic Reasoning over Hierarchical Memory for Long-Form Video Understanding. Yufei Yin, Qianke Meng, Minghao Chen, Jiajun Ding, Zhenwei Shao, Zhou Yu. CVPR 2026.
       

LongVideo-R1: Smart Navigation for Low-cost Long Video Understanding. Jihao Qiu, Lingxi Xie, Xinyue Huo, Qi Tian, Qixiang Ye. Arxiv 2026.

See It, Say It, Sorted: An Iterative Training-Free Framework for Visually-Grounded Multimodal Reasoning in LVLMs. Yongchang Zhang, Xianzheng Ma, Tianyi Liu, Guangquan Zhou, Yang Chen. Arxiv 2026.

VideoAtlas: Navigating Long-Form Video in Logarithmic Compute. Mohamed Eltahir, Ali Habibullah, Yazan Alshoibi, Lama Ayash, Tanveer Hussain, Naeemullah Khan. Arxiv 2026.

CoPE-VideoLM: Leveraging Codec Primitives For Efficient Video Language Modeling. Sayan Deb Sarkar, Rémi Pautrat, Ondrej Miksik, Marc Pollefeys, Iro Armeni, Mahdi Rad, Mihai Dusmanu. Arxiv 2026.

Aligning What Vision-Language Models See and Perceive with Adaptive Information Flow. Chengxin Liu, Wonseok Choi, Chenshuang Zhang, Tae-Hyun Oh. CVPR 2026.

StreamKV: Streaming Video Question-Answering with Segment-based KV Cache Retrieval and Compression. Yilong Chen, Xiang Bai, Zhibin Wang, Chengyu Bai, Yuhan Dai, Ming Lu, Shanghang Zhang. Arxiv 2025.

Scaling the Long Video Understanding of Multimodal Large Language Models via Visual Memory Mechanism. Zhuo Chen, Ziyi Lin, Xiaohan Ding, Jing Zhang, Yike Li, Jiawei Chen, Bo Zheng, Jieping Ye. CVPR 2026.

SLAP: The Semantic Least Action Principle for Variational Video-Language Modeling. Xiang Fang, Wanlong Fang. ICML 2026.

Towards Effective Long-Video Event Prediction via Multi-Level Event Semantics Mining. Bo Peng, YuanJie Lyu, PengGang Qin, Tong Xu. Arxiv 2026.

Video2LoRA: Parametric Video Internalization for Vision-Language Models. Manan Suri, Sarvesh Baskar, Dinesh Manocha. Arxiv 2026.

Reflect-R1: Evidence-Driven Reflection for Self-Correction in Long Video Understanding. Shuimu Chen, Yuteng Chen, Yuanshen Guan, Zebang Cheng, Zeyu Zhang, Shengqian Qin, Bin Xia, Jiaran Li, Wenming Yang, Fei Ma. ECCV 2026.

Light-Omni: Reflex over Reasoning in Agentic Video Understanding with Long-Term Memory. Chang Nie, Jiaju Wei, Junlan Feng, Chaoyou Fu, Caifeng Shan. Arxiv 2026.

VideoChat3: Fully Open Video MLLM for Efficient and Generalist Video Understanding. Xinhao Li, Yuhan Zhu, Xiangyu Zeng, Yuhao Dong, Haoning Wu, Zhiqiu Zhang, Yuandong Yang, Changlian Ma, Qingyu Zhang, Yansong Shi, Xinyu Chen, Haoran Chen, Zizheng Huang, Jun Zhang, Kun Ouyang, Lin Sui, et al.. Arxiv 2026.

Audio-Visual Flamingo: Open Audio-Visual Intelligence for Long and Complex Videos. Sreyan Ghosh, Arushi Goel, Kaousheik Jayakumar, Lasha Koroshinadze, Nishit Anand, Siddharth Gururani, Hanrong Ye, Pritam Biswas, Yuanhang Su, Ehsan Hosseini-Asl, Sang-gil Lee, Zhifeng Kong, Jaehyeon Kim, Sungwon Kim, S Sakshi, Ramani Duraiswami, et al.. Arxiv 2026.

ConsiSpace: Learning Geometric Consistency Matters for Video Spatial Reasoning. Ting Huang, Zhenyu Zhang, Wenyuan Huang, Jian Yang, Hao Tang. Arxiv 2026.

TimeLens2: Generalist Video Temporal Grounding with Multimodal LLMs. Yuhan Zhu, Changlian Ma, Xiangyu Zeng, Xinhao Li, Zhiqiu Zhang, Songze Li, Jun Zhang, Tianxiang Jiang, Yuandong Yang, Ziang Yan, Zikang Wang, Xinyu Chen, Haoran Chen, Shaowei Zhang, Limin Wang. Arxiv 2026.

14.2 Streaming / Online Video

InfiniPot-V: Memory-Constrained KV Cache Compression for Streaming Video Understanding. Minsoo Kim, Kyuhong Shim, Jungwook Choi, Simyung Chang. Arxiv 2025.

StreamForest: Efficient Online Video Understanding with Persistent Event Memory. Xiangyu Zeng, Kefan Qiu, Qingyu Zhang, Xinhao Li, Jing Wang, Jiaxin Li, Ziang Yan, Kun Tian, Meng Tian, Xinhai Zhao, Yi Wang, Limin Wang. NeurIPS 2025.

StreamingVLM: Real-Time Understanding for Infinite Video Streams. Ruyi Xu, Guangxuan Xiao, Yukang Chen, Liuning He, Kelly Peng, Yao Lu, Song Han. Arxiv 2025.

StreamingTOM: Streaming Token Compression for Efficient Video Understanding. Xueyi Chen, Keda Tao, Kele Shao, Huan Wang. Arxiv 2025.

LiveStar: Live Streaming Assistant for Real-World Online Video Understanding. Zhenyu Yang, Kairui Zhang, Yuhang Hu, Bing Wang, Shengsheng Qian, Bin Wen, Fan Yang, Tingting Gao, Weiming Dong, Changsheng Xu. NeurIPS 2025.

TimeSearch-R: Adaptive Temporal Search for Long-Form Video Understanding via Self-Verification Reinforcement Learning. Junwen Pan, Qizhe Zhang, Rui Zhang, Ming Lu, Xin Wan, Yuan Zhang, Chang Liu, Qi She. Arxiv 2025.

HERMES: KV Cache as Hierarchical Memory for Efficient Streaming Video Understanding. Haowei Zhang, Shudong Yang, Jinlan Fu, See-Kiong Ng, Xipeng Qiu. Arxiv 2026.

Speak While Watching: Unleashing TRUE Real-Time Video Understanding Capability of Multimodal Large Language Models. Junyan Lin, Junlong Tong, Hao Wu, Jialiang Zhang, Jinming Liu, Xin Jin, Xiaoyu Shen. Arxiv 2026.

OmniMem: Perturbation-aware Memory Compression for Streaming Audio-Visual LLMs. Guangzhi Sun, Yixuan Li, Yudong Yang, Chao Zhang. Arxiv 2026.

XStreamVGGT: Extremely Memory-Efficient Streaming Vision Geometry Grounded Transformer with KV Cache Compression. Zunhai Su, Weihao Ye, Hansen Feng, Keyu Fan, Jing Zhang, Dahai Yu, Zhengwu Liu, Ngai Wong. Arxiv 2026.

CurveStream: Boosting Streaming Video Understanding in MLLMs via Curvature-Aware Hierarchical Visual Memory Management. Chao Wang, Xudong Tan, Jianjian Cao, Kangcong Li, Tao Chen. Arxiv 2026.

PEARL: Personalized Streaming Video Understanding Model. Yuanhong Zheng, Ruichuan An, Xiaopeng Lin, Yuxing Liu, Sihan Yang, Huanyu Zhang, Haodong Li, Qintong Zhang, Renrui Zhang, Guopeng Li, Yifan Zhang, Yuheng Li, Wentao Zhang. Arxiv 2026.

SimpleStream: A Simple Baseline for Streaming Video Understanding. Yujiao Shen, Shulin Tian, Jingkang Yang, Ziwei Liu. Arxiv 2026.

MovieChat: From Dense Token to Sparse Memory for Long Video Understanding. Enxin Song, Wenhao Chai, Guanhong Wang, Yucheng Zhang, Haoyang Zhou, Feiyang Wu, Haozhe Chi, Xun Guo, Tian Ye, Yanting Zhang, Yan Lu, Jenq-Neng Hwang, Gaoang Wang. CVPR 2024.

MovieChat+: Question-aware Sparse Memory for Long Video Question Answering. Enxin Song, Wenhao Chai, Tian Ye, Jenq-Neng Hwang, Xi Li, Gaoang Wang. TPAMI.

Towards a Dynamic and Fixed-budget Memory Bank for Efficient Streaming Video Understanding. Baiyang Song, Yuli Lin, Qiong Wu, Tao Chen, Jun Peng, Xiao Chen, Yiyi Zhou, Rongrong Ji. Arxiv 2026.

FOLIO: Focused Semantic Memory for Streaming Video Understanding. Haoyang Fan, Dhruv Parikh, Anvitha Ramachandran, Sameh Gobriel, Nilesh Jain, Rajgopal Kannan, Viktor Prasanna. Arxiv 2026.

Imprint: Online Memory Compression for Long-Horizon Egocentric QA. Kousik Das, Debaditya Roy. Arxiv 2026.

ProtoKV: Streaming Video Understanding under Delayed Query with Summary-State Memory. Le Tu Ngoc Minh, Jinyeong Lim, Dongsu Han. Arxiv 2026.

LiveStarPro: Proactive Streaming Video Understanding with Hierarchical Memory for Long-Horizon Streams. Zhenyu Yang, Kairui Zhang, Bing Wang, Shengsheng Qian, Changsheng Xu. Arxiv 2026.

ReflectWorld-MM: An Entity-Oriented Multimodal Memory System for Open-Ended Video Streams. Xiaokang Ma, Yifan Sun, Zhihong Jin, Jie Gu, Yudong Luo, Shenyi Shao, Chu Tang, Jingmin Chen, Li Pu. Arxiv 2026.

GuideMe: Multi-Domain Task Guidance and Intervention in Streaming Video. Fang Liu, Jinpeng Chen, Ke Xu, Yuhao Liu, Huankang Guan, Xudong Lu, Bo Yang, Gerhard Hancke, Rui Liu, Rynson W. H. Lau. Arxiv 2026.

14.3 Frame / Token Selection & Visual Compression

Keyframe-oriented Vision Token Pruning: Enhancing Efficiency of Large Vision Language Models on Long-Form Video Processing. Yudong Liu, Jingwei Sun, Yueqian Lin, Jingyang Zhang, Ming Yin, Qinsi Wang, Jianyi Zhang, Hai Li, Yiran Chen. Arxiv 2025.

DynTok: Dynamic Compression of Visual Tokens for Efficient and Effective Video Understanding. Hongzhi Zhang, Jingyuan Zhang, Xingguang Ji, Qi Wang, Fuzheng Zhang. Arxiv 2025.

Machine Mental Imagery: Empower Multimodal Reasoning with Latent Visual Tokens. Zeyuan Yang, Xueyang Yu, Delin Chen, Maohao Shen, Chuang Gan. Arxiv 2025.

DyCoke: Dynamic Compression of Tokens for Fast Video Large Language Models. Keda Tao, Can Qin, Haoxuan You, Yang Sui, Huan Wang. ICCV 2025.

HiPrune: Training-Free Visual Token Pruning via Hierarchical Attention in Vision-Language Models. Jizhihui Liu, Feiyi Du, Guangdao Zhu, Niu Lian, Jun Li, Bin Chen. Arxiv 2025.

Representation Shift: Unifying Token Compression with FlashAttention. Joonmyung Choi, Sanghyeok Lee, Byungoh Ko, Eunseo Kim, Jihyung Kil, Hyunwoo J. Kim. ICCV 2025.

A Glimpse to Compress: Dynamic Visual Token Pruning for Large Vision-Language Models. Quan-Sheng Zeng, Yunheng Li, Qilong Wang, Peng-Tao Jiang, Zuxuan Wu, Ming-Ming Cheng, Qibin Hou. Arxiv 2025.

VFlowOpt: A Token Pruning Framework for LMMs with Visual Information Flow-Guided Optimization. Sihan Yang, Runsen Xu, Chenhang Cui, Tai Wang, Dahua Lin, Jiangmiao Pang. ICCV 2025.

AdaptInfer: Adaptive Token Pruning for Vision-Language Model Inference with Dynamical Text Guidance. Weichen Zhang, Zhui Zhu, Ningbo Li, Kebin Liu, Yunhao Liu. Arxiv 2025.

Fourier-VLM: Compressing Vision Tokens in the Frequency Domain for Large Vision-Language Models. Huanyu Wang, Jushi Kai, Haoli Bai, Lu Hou, Bo Jiang, Ziwei He, Zhouhan Lin. Arxiv 2025.

Why 1 + 1 < 1 in Visual Token Pruning: Beyond Naive Integration via Multi-Objective Balanced Covering. Yangfu Li, Hongjian Zhan, Tianyi Chen, Qi Liu, Yue Lu. Arxiv 2025.

Seeing More, Saying More: Lightweight Language Experts are Dynamic Video Token Compressors. Xiangchen Wang, Jinrui Zhang, Teng Wang, Haigang Zhang, Feng Zheng. EMNLP 2025.

LightVLM: Accelerating Large Multimodal Models with Pyramid Token Merging and KV Cache Compression. Lianyu Hu, Fanhua Shang, Wei Feng, Liang Wan. EMNLP 2025.

Training-Free Token Pruning via Zeroth-Order Gradient Estimation in Vision-Language Models. Youngeun Kim, Youjia Zhang, Huiling Liu, Aecheon Jung, Sunwoo Lee, Sungeun Hong. Arxiv 2025.

VideoNSA: Native Sparse Attention Scales Video Understanding. Enxin Song, Wenhao Chai, Shusheng Yang, Ethan Armand, Xiaojun Shan, Haiyang Xu, Jianwen Xie, Zhuowen Tu. ICLR 2026.

MARC: Memory-Augmented RL Token Compression for Efficient Video Understanding. Peiran Wu, Zhuorui Yu, Yunze Liu, Chi-Hao Wu, Enmin Zhou, Junxiao Shen. Arxiv 2025.

D-CoDe: Scaling Image-Pretrained VLMs to Video via Dynamic Compression and Question Decomposition. Yiyang Huang, Yizhou Wang, Yun Fu. EMNLP 2025.

ZSPAPrune: Zero-Shot Prompt-Aware Token Pruning for Vision-Language Models. Pu Zhang, Yuwei Li, Xingyuan Xian, Guoming Tang. Arxiv 2025.

SparseVILA: Decoupling Visual Sparsity for Efficient VLM Inference. Samir Khaki, Junxian Guo, Jiaming Tang, Shang Yang, Yukang Chen, Konstantinos N. Plataniotis, Yao Lu, Song Han, Zhijian Liu. Arxiv 2025.

VisionSelector: End-to-End Learnable Visual Token Compression for Efficient Multimodal LLMs. Jiaying Zhu, Yurui Zhu, Xin Lu, Wenrui Yan, Dong Li, Kunlin Liu, Xueyang Fu, Zheng-Jun Zha. Arxiv 2025.

Accelerating Vision Transformers with Adaptive Patch Sizes. Rohan Choudhury, JungEun Kim, Jinhyung Park, Eunho Yang, László A. Jeni, Kris M. Kitani. Arxiv 2025.

SCOPE: Saliency-Coverage Oriented Token Pruning for Efficient Multimodel LLMs. Jinhong Deng, Wen Li, Joey Tianyi Zhou, Yang He. NeurIPS 2025.

FLoC: Facility Location-Based Efficient Visual Token Compression for Long Video Understanding. Janghoon Cho, Jungsoo Lee, Munawar Hayat, Kyuwoong Hwang, Fatih Porikli, Sungha Choi. Arxiv 2025.

Can Visual Input Be Compressed? A Visual Token Compression Benchmark for Large Multimodal Models. Tianfan Peng, Yuntao Du, Pengzhou Ji, Shijie Dong, Kailin Jiang, Mingchuan Ma, Yijun Tian, Jinhe Bi, Qian Li, Wei Du, Feng Xiao, Lizhen Cui. Arxiv 2025.

VideoCompressa: Data-Efficient Video Understanding via Joint Temporal Compression and Spatial Reconstruction. Shaobo Wang, Tianle Niu, Runkang Yang, Deshan Liu, Xu He, Zichen Wen, Conghui He, Xuming Hu, Linfeng Zhang. Arxiv 2025.

FastMMoE: Accelerating Multimodal Large Language Models through Dynamic Expert Activation and Routing-Aware Token Pruning. Guoyang Xia, Yifeng Ding, Fengfa Li, Lei Ren, Wei Chen, Fangxiang Feng, Xiaojie Wang. Arxiv 2025.

LLaVA-UHD v3: Progressive Visual Compression for Efficient Native-Resolution Encoding in MLLMs. Shichu Sun, Yichen Zhang, Haolin Song, Zonghao Guo, Chi Chen, Yidan Zhang, Yuan Yao, Zhiyuan Liu, Maosong Sun. Arxiv 2025.

VLM-Pruner: Buffering for Spatial Sparsity in an Efficient VLM Centrifugal Token Pruning Paradigm. Zhenkai Wu, Xiaowen Ma, Zhenliang Ni, Dengming Zhang, Han Shu, Xin Jiang, Xinghao Chen. Arxiv 2025.

UniComp: Rethinking Video Compression Through Informational Uniqueness. Chao Yuan, Shimin Chen, Minliang Lin, Limeng Qiao, Guanglu Wan, Lin Ma. Arxiv 2025.

Soft Tail-dropping for Adaptive Visual Tokenization. Zeyuan Chen, Kai Zhang, Zhuowen Tu, Yuanjun Xiong. Arxiv 2026.

OneVision-Encoder: Codec-Aligned Sparsity as a Foundational Principle for Multimodal Intelligence. Feilong Tang, Xiang An, Yunyao Yan, Yin Xie, Bin Qin, Kaicheng Yang, Yifei Shen, Yuanhan Zhang, Chunyuan Li, Shikun Feng, Changrui Chen, Huajie Tan, Ming Hu, Manyuan Zhang, Bo Li, Ziyong Feng, Ziwei Liu, Zongyuan Ge, Jiankang Deng. Arxiv 2026.

Temporal Gains, Spatial Costs: Revisiting Video Fine-Tuning in Multimodal Large Language Models. Linghao Zhang, Jungang Li, Yonghua Hei, Sicheng Tao, Song Dai, Yibo Yan, Zihao Dongfang, Weiting Liu, Chenxi Qin, Hanqian Li, Xin Zou, Jiahao Zhang, Shuhang Xun, Haiyun Jiang, Xuming Hu. Arxiv 2026.

Think-Clip-Sample: Slow-Fast Frame Selection for Video Understanding. Wenhui Tan, Ruihua Song, Jiaze Li, Jianzhong Ju, Zhenbo Luo. ICASSP 2026.

KeyVideoLLM: Towards Large-scale Video Keyframe Selection. Hao Liang, Jiapeng Li, Tianyi Bai, Chong Chen, Conghui He, Bin Cui, Wentao Zhang. Arxiv 2024.

Adaptive Keyframe Sampling for Long Video Understanding. Xi Tang, Jihao Qiu, Lingxi Xie, Yunjie Tian, Jianbin Jiao, Qixiang Ye. CVPR 2025.

Logic-in-Frames: Dynamic Keyframe Search via Visual Semantic-Logical Verification for Long Video Understanding. Weiyu Guo, Ziyang Chen, Shaoguang Wang, Jianxiang He, Yijie Xu, Jinhui Ye, Ying Sun, Hui Xiong. Arxiv 2025.

Q-Frame: Query-aware Frame Selection and Multi-Resolution Adaptation for Video-LLMs. Shaojie Zhang, Jiahui Yang, Jianqin Yin, Zhenbo Luo, Jian Luan. ICCV 2025.

FrameThinker: Learning to Think with Long Videos via Multi-Turn Frame Spotlighting. Zefeng He, Xiaoye Qu, Yafu Li, Siyuan Huang, Daizong Liu, Yu Cheng. Arxiv 2025.

From Frames to Clips: Efficient Key Clip Selection for Long-Form Video Understanding. Guangyu Sun, Archit Singhal, Burak Uzkent, Mubarak Shah, Chen Chen, Garin Kessler. Arxiv 2025.

A.I.R.: Enabling Adaptive, Iterative, and Reasoning-based Frame Selection For Video Question Answering. Yuanhao Zou, Shengji Jin, Andong Deng, Youpeng Zhao, Jun Wang, Chen Chen. Arxiv 2025.

FOCUS: Efficient Keyframe Selection for Long Video Understanding. Zirui Zhu, Hailun Xu, Yang Luo, Yong Liu, Kanchan Sarkar, Zhenheng Yang, Yang You. Arxiv 2025.

Divide, then Ground: Adapting Frame Selection to Query Types for Long-Form Video Understanding. Jialuo Li, Bin Li, Jiahao Li, Yan Lu. Arxiv 2025.

Unified Spatio-Temporal Token Scoring for Efficient Video VLMs. Jianrui Zhang, Yue Yang, Rohun Tripathi, Winson Han, Ranjay Krishna, Christopher Clark, Yong Jae Lee, Sangho Lee. Arxiv 2026.

Shot-Aware Frame Sampling for Video Understanding. Mengyu Zhao, Di Fu, Yongyu Xie, Jiaxing Zhang, Zhigang Yuan, Shirin Jalali, Yong Cao. Arxiv 2026.

HiMu: Hierarchical Multimodal Frame Selection for Long Video Question Answering. Dan Ben-Ami, Gabriele Serussi, Kobi Cohen, Chaim Baskin. Arxiv 2026.

HORNet: Task-Guided Frame Selection for Video Question Answering with Vision-Language Models. Xiangyu Bai, Bishoy Galoaa, Sarah Ostadabbas. Arxiv 2026.

Adaptive Greedy Frame Selection for Long Video Understanding. Yuning Huang, Fengqing Zhu. Arxiv 2026.

ResAdapt: Adaptive Resolution for Efficient Multimodal Reasoning. Huanxuan Liao, Zhongtao Jiang, Yupu Hao, Yuqiao Tan, Shizhu He, Ben Wang, Jun Zhao, Kun Xu, Kang Liu. Arxiv 2026.

AuroraLong: Bringing RNNs Back to Efficient Open-Ended Video Understanding. Weili Xu, Enxin Song, Wenhao Chai, Xuexiang Wen, Tian Ye, Gaoang Wang. ICCV 2025.

Unified Spatiotemporal Token Compression for Video-LLMs. Junhao Du, Jialong Xue, Anqi Li, Jincheng Dai, Guo Lu. CVPR 2026.

HieraVid: Hierarchical Token Pruning for Fast Video Large Language Models. Yansong Guo, Chaoyang Zhu, Jiayi Ji, Jianghang Lin, Liujuan Cao. Arxiv 2026.

GroundVTS: Visual Token Sampling in Multimodal Large Language Models for Video Temporal Grounding. Rong Fan, Kaiyan Xiao, Minghao Zhu, Liuyi Wang, Kai Dai, Zhao Yang. Arxiv 2026.

KiToke: Kernel-based Interval-aware Token Compression for Video Large Language Models. Haifeng Huang, Yang Li. Arxiv 2026.

TransPrune: Token Transition Pruning for Efficient Large Vision-Language Model. Ao Li, Yuxiang Duan, Jinghui Zhang, Congbo Ma, Yutong Xie, Gustavo Carneiro, Mohammad Yaqub, Hu Wang. CVPR 2026.

VL-Cache: Sparsity and Modality-Aware KV Cache Compression for Vision-Language Model Inference Acceleration. Dezhan Tu, Danylo Vashchilenko, Yuzhe Lu, Panpan Xu. Arxiv 2024.

Exploring the Limits of KV Cache Compression in Visual Autoregressive Transformers. Bo Chen, Xiaoyu Li, Yekun Ke, Yingyu Liang, Zhenmei Shi, Zhao Song. Arxiv 2025.

VScan: Rethinking Visual Token Reduction for Efficient Large Vision-Language Models. Ce Zhang, Kaixin Ma, Tianqing Fang, Wenhao Yu, Hongming Zhang, Zhisong Zhang, Yaqi Xie, Katia Sycara, Haitao Mi, Dong Yu. Arxiv 2025.

Frequency-Aware Token Reduction for Efficient Vision Transformer. Dong-Jae Lee, Jiwan Hur, Jaehyun Choi, Jaemyung Yu, Junmo Kim. NeurIPS 2025.

Dynamic-LLaVA: Efficient Multimodal Large Language Models via Dynamic Vision-language Context Sparsification. Wenxuan Huang, Zijie Zhai, Yunhang Shen, Shaoshen Cao, Fei Zhao, Xiangfeng Xu, Zheyu Ye, Shaohui Lin. Arxiv 2024.

LOOK-M: Look-Once Optimization in KV Cache for Efficient Multimodal Long-Context Inference. Zhongwei Wan, Ziang Wu, Che Liu, Jinfa Huang, Zhihong Zhu, Peng Jin, Longyue Wang, Li Yuan. Arxiv 2024.

AIM: Adaptive Inference of Multi-Modal LLMs via Token Merging and Pruning. Yiwu Zhong, Zhuoming Liu, Yin Li, Liwei Wang. Arxiv 2024.

CIVIC: End-to-End Sequence Compactness for Efficient Vision-Language Models. Fengze Yang, Bo Yu, Xuewen Luo, Cathy Liu, Chenxi Liu. Arxiv 2026.

PEEK: Picking Essential frames via Efficient Knowledge distillation. Killian Steunou, Anas Filali Razzouki, Khalil Guetari, Mounim A. El-Yacoubi, Yannis Tevissen. Arxiv 2026.

14.4 Long Document & Image OCR

Long-document understanding, multi-page OCR, and visually-rich-document papers (poster generation, image-text alignment, multi-image OCR) are collected here. Document-grounded benchmarks remain in §18.

PostDoc: Generating Poster from a Long Multimodal Document Using Deep Submodular Optimization. Vijay Jaisankar, Sambaran Bandyopadhyay, Kalp Vyas, Varre Chaitanya, Shwetha Somasundaram. Arxiv 2024.

MATE: Meet At The Embedding -- Connecting Images with Long Texts. Young Kyun Jang, Junmo Kang, Yong Jae Lee, Donghyun Kim. Arxiv 2024.

ADMIRE: ADaptive method to enhance Multiple Image REsolutions in text-rich multi-image understanding. Qipeng Zhu, Xiong Wang, Zhihong Lu, Jiangwei Lao, Congyun Jin, Jie Chen, Yingzhe Peng, Qi Zhu, Lianzhen Zhong, Jiajia Liu, Peng Wei, Jian Wang. KDD 2025.

14.5 Vision-Language-Action & Embodied Long Horizon

SlowFast-VGen: Slow-Fast Learning for Action-Driven Long Video Generation. Yining Hong, Beide Liu, Maxine Wu, Yuanhao Zhai, Kai-Wei Chang, Lingjie Li, Kevin Lin, Chung-Ching Lin, Jianfeng Wang, Zhengyuan Yang, Yingnian Wu, Lijuan Wang. Arxiv 2024.
       

EfficientVLA: Training-Free Acceleration and Compression for Vision-Language-Action Models. Yantai Yang, Yuhao Wang, Zichen Wen, Luo Zhongwei, Chang Zou, Zhipeng Zhang, Chuan Wen, Linfeng Zhang. Arxiv 2025.

Compressor-VLA: Instruction-Guided Visual Token Compression for Efficient Robotic Manipulation. Juntao Gao, Feiyang Ye, Jing Zhang, Wenjing Qian. Arxiv 2025.

Recurrent Reasoning with Vision-Language Models for Estimating Long-Horizon Embodied Task Progress. Yuelin Zhang, Sijie Cheng, Chen Li, Zongzhao Li, Yuxin Huang, Yang Liu, Wenbing Huang. CVPR 2026.

Fast-ThinkAct: Efficient Vision-Language-Action Reasoning via Verbalizable Latent Planning. Chi-Pin Huang, Yunze Man, Zhiding Yu, Min-Hung Chen, Jan Kautz, Yu-Chiang Frank Wang, Fu-En Yang. Arxiv 2026.

BFA++: Hierarchical Best-Feature-Aware Token Prune for Multi-View Vision Language Action Model. Haosheng Li, Weixin Mao, Zihan Lan, Hongwei Xiong, Hongan Wang, Chenyang Si, Ziwei Liu, Xiaoming Deng, Hua Chen. Arxiv 2026.

14.6 Long Video Generation

EasyAnimate: A High-Performance Long Video Generation Method based on Transformer Architecture. Jiaqi Xu, Xinyi Zou, Kunzhe Huang, Yunkuo Chen, Bo Liu, MengLi Cheng, Xing Shi, Jun Huang. Arxiv 2024.

Owl-1: Omni World Model for Consistent Long Video Generation. Yuanhui Huang, Wenzhao Zheng, Yuan Gao, Xin Tao, Pengfei Wan, Di Zhang, Jie Zhou, Jiwen Lu. Arxiv 2024.

Enhancing Multi-Text Long Video Generation Consistency without Tuning: Time-Frequency Analysis, Prompt Alignment, and Theory. Xingyao Li, Fengzhuo Zhang, Jiachun Pan, Yunlong Hou, Vincent Y. F. Tan, Zhuoran Yang. Arxiv 2024.

LongLive: Real-time Interactive Long Video Generation. Shuai Yang, Wei Huang, Ruihang Chu, Yicheng Xiao, Yuyang Zhao, Xianbang Wang, Muyang Li, Enze Xie, Yingcong Chen, Yao Lu, Song Han, Yukang Chen. Arxiv 2025.

SANA-WM: Efficient Minute-Scale World Modeling with Hybrid Linear Diffusion Transformer. Haoyi Zhu, Haozhe Liu, Yuyang Zhao, Tian Ye, Junsong Chen, Jincheng Yu, Tong He, Song Han, Enze Xie. Arxiv 2026.

SlotMemory: Object-Centric KV Memory for Streaming Long-Video Generation. Weijia Dou, Hui Li, Jiahao Cui, Lei Zhou, Jingdong Wang, Siyu Zhu. Arxiv 2026.

OmniMem: Scalable and Adaptive Memory Retrieval for Long Video Generation. Lin Zhao, Yushu Wu, Yifan Gong, Yanzhi Wang, Pu Zhao. Arxiv 2026.

Looped World Models. Hongyuan Adam Lu, Z.L. Victor Wei, Qun Zhang, Jinrui Zeng, Bowen Cao, Lingwei Meng, Mocheng Li, Zezhong Wang, Haonan Yin, Naifu Xue, Minyu Chen, Cenyuan Zhang, Zefan Zhang, Hao Wei, Jiawei Zhou, Haoran Xu, Hao Yang, Ronglai Zuo, Tongda Xu, Yonghao Li, Jian Chen, Hebin Wang, Zeyu Gao, Yang Li, Wei Zhao, Qimin Zhong, Siqi Liu, Yumeng Zhang, Leyan Cui, Zhangyu Wang, Wai Lam. Arxiv 2026.

MemLearner: Learning to Query Context memory for Video World Models. Jiwen Yu, Jianxiong Gao, Jianhong Bai, Yiran Qin, Kaiyi Huang, Quande Liu, Xintao Wang, Pengfei Wan, Kun Gai, Xihui Liu. ECCV 2026.

AlayaWorld: Interactive Long-Horizon World Modeling -- Full Technical Report. AlayaWorld Team, Kaipeng Zhang, Chuanhao Li, Yifan Zhan, Yongtao Ge, Yuanyang Yin, Jiaming Tan, Kang He, Liaoyuan Fan, Mingliang Zhai, Ruicong Liu, Xiaojie Xu, Xuangeng Chu, Zhen Li, Zhengyuan Lin, Zhixiang Wang, Zian Meng, Zihui Gao. Arxiv 2026.

AlayaWorld: Long-Horizon and Playable Video World Generation. AlayaWorld Team, Kaipeng Zhang, Chuanhao Li, Yifan Zhan, Yongtao Ge, Yuanyang Yin, Jiaming Tan, Kang He, Liaoyuan Fan, Ruicong Liu, Xiaojie Xu, Xuangeng Chu, Zhen Li, Zhengyuan Lin, Zhixiang Wang, Zian Meng, Zihui Gao. Arxiv 2026.

Self Gradient Forcing: Native Long Video Extrapolation. Junhao Zhuang, Shiyi Zhang, Yuxuan Bian, Yaowei Li, Yawen Luo, Yijun Liu, Weiyang Jin, Songchun Zhang, Xianglong He, Xuying Zhang, Haoran Li, Haoyang Huang, Zeyue Xue, Nan Duan. Arxiv 2026.

Surprise Forcing: What to Remember, When to Skip in Long Video Generation. Shuwei Shi, Zhen Li, Muyao Niu, Chuanhao Li, Bo Zheng, Kaipeng Zhang, Yinqiang Zheng. Arxiv 2026.

SlotMem: Character-Addressable Internal Memory for Narrative Long Video Generation. Yilai Liu, Xin Zhang, Shiyuan Zhang, Hongyang Du. Arxiv 2026.

Streaming Multi-Agent Autoregressive Diffusion Model with World State Registers. Sicheng Mo, Yuheng Li, Ziyang Leng, Krishna Kumar Singh, Bolei Zhou. Arxiv 2026.

FVAttn: Adaptive Sparse Attention with Runtime Load Balancing for Video Generation. Hao Liu, Chenghuan Huang, Ye Huang, Zhiying Wen, Hao Liu, Mohan Zhang, Chen Li, Ziyang Ma, Jing Lyu, Jiangsu Du. Arxiv 2026.

OPSD-V: On-Policy Self-Distillation for Post-Training Few-Step Autoregressive Video Generators. Hongyu Liu, Chun Wang, Feng Gao, Xuanhua He, Yue Ma, Ziyu Wan, Yong Zhang, Xiaoming Wei, Qifeng Chen. Arxiv 2026.

HyperVAttention: Efficient Sparse Attention with Spatio-Temporal Clustering for Video Diffusion. Dongyeun Lee, Amir Zandieh, Vahab Mirrokni, Junmo Kim, Insu Han. Arxiv 2026.

Infinite Worlds with Versatile Interactions. Zelin Gao, Qiuyu Wang, Jiapeng Zhu, Jingye Chen, Zichen Liu, Qingyan Bai, Jiahao Wang, Yufeng Yuan, Hanlin Wang, Yichong Lu, Ka Leong Cheng, Haojie Zhang, Jian Gao, Tianrui Feng, Yuzheng Liu, Yao Yao, Yinghao Xu, Xing Zhu, Yujun Shen, Hao Ouyang. Arxiv 2026.

Multiplayer Interactive World Models with Representation Autoencoders. Anthony Hu, Václav Volhejn, Adrien Ramanana Rahary, Chris Mulder, Aditya Makkar, Amélie Royer, Manu Orsini, Alyx Liao, Adam Jelley, Eloi Alonso, Florian Laurent, Fredrik Norén, James Swingos, Jan Hünermann, Kent Rollins, Lucas Hosseini, et al.. Arxiv 2026.

Closing the Loop: Training-Free Revisit Consistency for Autoregressive Generative Rendering. Wenchao Ma, Changran Liu, Sharon X. Huang, Haomiao Jiang. Arxiv 2026.

Imagined Rollouts are Kinematic, Not Dynamic: A Diagnosis of Long-Horizon World-Model Failure. Finn Rasmus Schäfer, Korbinian Moller, Yuan Gao, Christian Oefinger, Sebastian Schmidt, Johannes Betz. Arxiv 2026.

ABot-World-0: Infinite Interactive World Rollout on a Single Desktop GPU. Fan Jiang, Zhaoxu Sun, Mengchao Wang, Ziyu Zhu, Chiyu Wang, Yunpeng Zhang, Wenlin Liu, Yun Wang, Xue Zheng, Rui Sun, Junfeng Ni, Hongyu Pan, Zhongxu Sun, Fei Yu, Zengye Ge, Mengmeng Du, et al.. Arxiv 2026.

15. Long-Horizon Agents
15.1 General Long-Horizon Agents

A Real-World WebAgent with Planning, Long Context Understanding, and Program Synthesis. Izzeddin Gur, Hiroki Furuta, Austin V Huang, Mustafa Safdari, Yutaka Matsuo, Douglas Eck, Aleksandra Faust. ICLR 2024 Oral.

PEARL: Prompting Large Language Models to Plan and Execute Actions Over Long Documents. Simeng Sun, Yang Liu, Shuohang Wang, Dan Iter, Chenguang Zhu, Mohit Iyyer. EACL 2024.

GraphReader: Building Graph-based Agent to Enhance Long-Context Abilities of Large Language Models. Shilong Li, Yancheng He, Hangyu Guo, Xingyuan Bu, Ge Bai, Jie Liu, Jiaheng Liu, Xingwei Qu, Yangguang Li, Wanli Ouyang, Wenbo Su, Bo Zheng. Arxiv 2024.

AMAGO: Scalable In-Context Reinforcement Learning for Adaptive Agents. Jake Grigsby, Linxi Fan, Yuke Zhu. ICLR 2024 Spotlight.
       

Can Coding Agents Externalize Long-Context Processing? Weili Cao, Xunjian Yin, Bhuwan Dhingra, Shuyan Zhou. Arxiv 2026.

GenericAgent: A Token-Efficient Self-Evolving LLM Agent via Contextual Information Density Maximization (V1.0). Jiaqing Liang, Jinyi Han, Weijia Li, Xinyi Wang, Zhoujia Zhang, Zishang Jiang, Ying Liao, Tingyun Li, Ying Huang, Hao Shen, Hanyu Wu, Fang Guo, Keyi Wang, Zhonghua Hong, Zhiyu Lu, Lipeng Ma, Sihang Jiang, Yanghua Xiao. Arxiv 2026.

Optimus-1: Hybrid Multimodal Memory Empowered Agents Excel in Long-Horizon Tasks. Zaijing Li, Yuquan Xie, Rui Shao, Gongwei Chen, Dongmei Jiang, Liqiang Nie. Arxiv 2024.
       

LongAgent: Scaling Language Models to 128k Context through Multi-Agent Collaboration. Jun Zhao, Can Zu, Hao Xu, Yi Lu, Wei He, Yiwen Ding, Tao Gui, Qi Zhang, Xuanjing Huang. Arxiv 2024.

Chain of Agents: Large Language Models Collaborating on Long-Context Tasks. Yusen Zhang, Ruoxi Sun, Yanfei Chen, Tomas Pfister, Rui Zhang, Sercan Ö. Arik. Arxiv 2024.

Synergistic Multi-Agent Framework with Trajectory Learning for Knowledge-Intensive Tasks. Shengbin Yue, Siyuan Wang, Wei Chen, Xuanjing Huang, Zhongyu Wei. Arxiv 2024.

Task-Focused Memorization for Multimodal Agents. Tao Zou, Yichen He, Tian Qiu, Yuan Lin, Hang Li. Arxiv 2026.

ElasticMem: Latent Memory as a Learnable Resource for LLM Agents. Tao Feng, Chongrui Ye, Tianyang Luo, Jingjun Xu, Xueqiang Xu, Haozhen Zhang, Ge Liu, Jiaxuan You. Arxiv 2026.

LayerRoute: Input-Conditioned Adaptive Layer Skipping via LoRA Fine-Tuning for Agentic Language Models. Prateek Kumar Sikdar. Arxiv 2026.

Rethinking Continual Experience Internalization for Self-Evolving LLM Agents. Jingwen Chen, Wenkai Yang, Shengda Fan, Wenbo Nie, Chenxing Sun, Shaodong Zheng, Yangen Hu, Lu Pan, Ke Zeng, Yankai Lin. Arxiv 2026.

Learning While Acting: A Skill-Enhanced Test-Time Co-Evolution Framework for Online Lifelong Learning Agents. Bo Mao, Jie Zhou, Yutao Yang, Xin Li, Xian Wei, Qin Chen, Xingjiao Wu, Liang He. Arxiv 2026.

Rosetta Memory: Adaptive Memory for Cross-LLM Agents. Hao Yang, Shiqi Shen, Haoxuan Li, Zhipeng Wang, Zhi Gong, Xu Chen. Arxiv 2026.

From Player to Master: Enhancing Test-Time Learning of LLM Agents via Reinforcement Learning over Memory. Yishuo Cai, Xingyu Guo, Xuancheng Huang, Jinhua Du, Can Huang, Wenxuan Huang, Wenhan Ma, Yuyang Hu, Aohan Zeng, Jie Tang, Xu Sun. ICML 2026.

Memory Beyond Recall: A Dual-Process Cognitive Memory System for Self-Evolving LLM Agents. Tianxiang Fei, Mingyang Song, Mao Zheng, Xiang Yu. Arxiv 2026.

Connect the Dots: Training LLMs for Long-Lifecycle Agents with Cross-Domain Generalization Via Reinforcement Learning. Yanxi Chen, Weijie Shi, Yuexiang Xie, Boyi Hu, Yaliang Li, Bolin Ding, Jingren Zhou. Arxiv 2026.

Qwen-AgentWorld: Language World Models for General Agents. Yuxin Zuo, Zikai Xiao, Li Sheng, Fei Huang, Jianhong Tu, Yuxuan Liu, Tianyi Tang, Xiaomeng Hu, Yang Su, Qingfeng Lan, Yantao Liu, Qin Zhu, Yinger Zhang, Bowen Yu, Haiquan Zhao, Haiyang Xu, Jianxin Yang, Jiayang Cheng, Junyang Wang, Lianghao Deng, Mingfeng Xue, Tianyi Bai, Yang Fan, Yubo Ma, Yucheng Li, Zeyu Cui, Zhihai Wang, Zhihui Xie, Zhuorui Ye, An Yang, Dayiheng Liu, Jingren Zhou, Ning Ding. Arxiv 2026.

CompactionRL: Reinforcement Learning with Context Compaction for Long-Horizon Agents. Yujiang Li, Zhenyu Hou, Yi Jing, Jie Tang, Yuxiao Dong. Arxiv 2026.

Self-GC: Self-Governing Context for Long-Horizon LLM Agents. Xubin Hao, Hongjin Meng, Xin Yin, Jiawei Zhu, Chenpeng Cao. Arxiv 2026.

LLM Agents Are Latent Context Managers: Eliciting Self-Managed Context via a Proprioceptive Dashboard. Binyan Xu, Haitao Li, Kehuan Zhang. Arxiv 2026.

Diagnosing and Mitigating Context Rot in Long-horizon Search. Shijie Xia, Yikun Wang, Zhen Huang, Pengfei Liu. Arxiv 2026.

FlashRT: Agent Harness for Guiding Agents to Deploy Real-Time Multimodal Applications. Krish Agarwal, Zhuoming Chen, Yanyuan Qin, Zhenyu Gu, Atri Rudra, Beidi Chen. Arxiv 2026.

LLM-as-Code: Agentic Programming for Agent Harness. Junjia Qi, Zichuan Fu, Jingtong Gao, Wenlin Zhang, Hanyu Yan, Xian Wu, Xiangyu Zhao. Arxiv 2026.

Code as Agent Harness. Xuying Ning, Katherine Tieu, Dongqi Fu, Tianxin Wei, Zihao Li, Yuanchen Bei, Jiaru Zou, Mengting Ai, Zhining Liu, Ting-Wei Li, Lingjie Chen, Yanjun Zhao, Ke Yang, Bingxuan Li, Cheng Qian, Gaotang Li, et al.. Arxiv 2026.

Harness Handbook: Making Evolving Agent Harnesses Readable,Navigable, and Editable. Ruhan Wang, Yucheng Shi, Zongxia Li, Zhongzhi Li, Yue Yu, Junyao Yang, Kishan Panaganti, Haitao Mi, Dongruo Zhou, Leoweiliang. Arxiv 2026.

MemoHarness: Agent Harnesses That Learn from Experience. Yue Huang, Wenjie Wang, Han Bao, Yuchen Ma, Xiaonan Luo, Yi Nian, Haomin Zhuang, Zheyuan Liu, Yue Zhao, Xiangliang Zhang. Arxiv 2026.

ToFu: A White-Box, Token-Efficient Agent Harness for Researchers. Junhao Ruan, Yuan Ge, Bei Li, Yongjing Yin, Yuchun Fan, Xin Chen, Jingang Wang, Chenglong Wang, Jingbo Zhu, Tong Xiao. Arxiv 2026.

Recursive Harness Self-Improvement. Hyunin Lee, Jinglue Xu, Jeffrey Seely, Donghyun Lee, Matei Zaharia, Yujin Tang. Arxiv 2026.

Self-Evolving Agent Harnesses via Gated Semantic Quality-Diversity. Xiaotian Luo, Fengxingyu Wang, Chuanrui Hu, Dizhan Xue, Yafeng Deng. Arxiv 2026.

The Harness Effect: How Orchestration Design Sets the Token Economics of Enterprise Agentic AI. Muayad Sayed Ali, Aliaksandra Novik, Anji Boddupally, Artem Yavorskyi, Chris Nickerson, Daniel Rica, Emily DuGranrut, Felix Leung, Garrett Prince, Grace Barnett, Heath Robinson, Hosain Al Ahmad, Jesse Resnick, Juan Carlos Farah, Jyothi Swaroop Meruga, Leonid Kuznetsov, et al.. Arxiv 2026.

StructAgent: Harness Long-horizon Digital Agents with Unified Causal Structure. Wenyi Wu, Sibo Zhu, Kun Zhou, Aayush Salvi, Zixuan Song, Biwei Huang. Arxiv 2026.

EvolvingWorld: An Open-Schema Framework for Co-Evolving Role-Play Agents and World Model in Interactive Literary World. Qing Zong, Yue Guo, Mengxin Yang, Yiwen Guo, Yangqiu Song. Arxiv 2026.

ToolVerse: Unlocking Massive Environments and Long-Horizon Tasks for Agentic Reinforcement Learning. Shuaiyu Zhou, Fengpeng Yue, Zengjie Hu, Yuanzhe Shen, Chenyang Zhang, feng hong, Cao Liu, Ke Zeng. Arxiv 2026.

TurnOPD: Making On-Policy Distillation Turn-Aware for Efficient Long-Horizon Agent Training. Yuhang Zhou, Kai Zheng, Haoling Li, Dengyun Peng, Can Xu, Jingjing Chen. Arxiv 2026.

DSWorld: A Data Science World Model for Efficient Autonomous Agents. Zherui Yang, Fan Liu, Hao Liu. Arxiv 2026.

JANUS: Foreseeing Latent Risk for Long-Horizon Agent Safety. Yuan Xiong, Linji Hao, Shizhu He, Yequan Wang, Lijun Li. Arxiv 2026.

Scoped Verification for Reliable Long-Horizon Agentic Context Evolution under Distribution Shift. Dan C. Hsu, Luke Lu. Arxiv 2026.

Is Progressive Disclosure All You Need for Long-Context Agents?. Yifeng He, Yinzhe Zhao, Jicheng Wang, Hao Chen. Arxiv 2026.

TokenPilot: Cache-Efficient Context Management for LLM Agents. Buqiang Xu, Zirui Xue, Dianmou Chen, Chenyang Fu, Chiyu Wu, Caiying Huang, Chen Jiang, Jizhan Fang, Xinle Deng, Yijun Chen, Yunzhi Yao, Xuehai Wang, Jin Shang, Gong Yu, Ningyu Zhang. Arxiv 2026.

HarnessX: A Composable, Adaptive, and Evolvable Agent Harness Foundry. Tingyang Chen, Shuo Lu, Kang Zhao, Weicheng Meng, Hanlin Teng, Tianhao Li, Chao Li, Xule Liu, Jian Liang, Zhizhong Zhang, Yuan Xie, Heng Qu, Kun Shao, Jian Luan. Arxiv 2026.

ECHO: Prune To Act, Trace To Learn With Selective Turn Memory In Agentic RL. Zijun Xie, Binbin Zheng, Enlei Gong, Jihua Liu, Yuyang You, Lingfeng Liu, Jiayao Tang, Guanqun Zhao, Aoqi Hu, Zeyu Chen. Arxiv 2026.

LongSeeker: Elastic Context Orchestration for Long-Horizon Search Agents. Yijun Lu, Rui Ye, Yuwen Du, Jiajun Wang, Songhua Liu, Siheng Chen. Arxiv 2026.

MementoGUI: Learning Agentic Multimodal Memory Control for Long-Horizon GUI Agents. Ziyun Zeng, Hang Hua, Bocheng Zou, Mu Cai, Rogerio Feris, Jiebo Luo. Arxiv 2026.

ContextBudget: Budget-Aware Context Management for Long-Horizon Search Agents. Yong Wu, YanZhao Zheng, TianZe Xu, ZhenTao Zhang, YuanQiang Yu, JiHuai Zhu, Chao Ma, BinBin Lin, BaoHua Dong, HangCheng Zhu, RuoHui Huang, Gang Yu. Arxiv 2026.

HARBOR: Automated Harness Optimization. Biswa Sengupta, Jinhua Wang. Arxiv 2026.

Beyond Compaction: Structured Context Eviction for Long-Horizon Agents. Andrew Semenov, Svyatoslav Dorofeev. Arxiv 2026.

15.2 Video-Centric Agents

DreamFactory: Pioneering Multi-Scene Long Video Generation with a Multi-Agent Framework. Zhifei Xie, Daniel Tang, Dingwei Tan, Jacques Klein, Tegawend F. Bissyand, Saad Ezzini. Arxiv 2024.

VCA: Video Curious Agent for Long Video Understanding. Zeyuan Yang, Delin Chen, Xueyang Yu, Maohao Shen, Chuang Gan. Arxiv 2024.

Deep Video Discovery: Agentic Search with Tool Use for Long-form Video Understanding. Xiaoyi Zhang, Zhaoyang Jia, Zongyu Guo, Jiahao Li, Bin Li, Houqiang Li, Yan Lu. Arxiv 2025.

Flow4Agent: Long-form Video Understanding via Motion Prior from Optical Flow. Ruyang Liu, Shangkun Sun, Haoran Tang, Ge Li, Wei Gao. ICCV 2025.

Vgent: Graph-based Retrieval-Reasoning-Augmented Generation For Long Video Understanding. Xiaoqian Shen, Wenxuan Zhang, Jun Chen, Mohamed Elhoseiny. NeurIPS 2025.

LongVT: Incentivizing "Thinking with Long Videos" via Native Tool Calling. Zuhao Yang, Sudong Wang, Kaichen Zhang, Keming Wu, Sicong Leng, Yifan Zhang, Chengwei Qin, Shijian Lu, Xingxuan Li, Lidong Bing. Arxiv 2025.

WorldMM: Dynamic Multimodal Memory Agent for Long Video Reasoning. Woongyeong Yeo, Kangsan Kim, Jaehong Yoon, Sung Ju Hwang. Arxiv 2025.

EEA: Exploration-Exploitation Agent for Long Video Understanding. Te Yang, Xiangyu Zhu, Bo Wang, Quan Chen, Peng Jiang, Zhen Lei. Arxiv 2025.

SAGE: Training Smart Any-Horizon Agents for Long Video Reasoning with Reinforcement Learning. Jitesh Jain, Jialuo Li, Zixian Ma, Jieyu Zhang, Chris Dongjoo Kim, Sangho Lee, Rohun Tripathi, Tanmay Gupta, Christopher Clark, Humphrey Shi. Arxiv 2025.

Hierarchical Long Video Understanding with Audiovisual Entity Cohesion and Agentic Search. Xinlei Yin, Xiulian Peng, Xiao Li, Zhiwei Xiong, Yan Lu. Arxiv 2026.

Symphony: A Cognitively-Inspired Multi-Agent System for Long-Video Understanding. Haiyang Yan, Hongyun Zhou, Peng Xu, Xiaoxue Feng, Mengyi Liu. Arxiv 2026.

VideoSeek: Long-Horizon Video Agent with Tool-Guided Seeking. Jingyang Lin, Jialian Wu, Jiang Liu, Ximeng Sun, Ze Wang, Xiaodong Yu, Jiebo Luo, Zicheng Liu, Emad Barsoum. CVPR 2026.

EVA: Efficient Reinforcement Learning for End-to-End Video Agent. Yaolun Zhang, Ruohui Wang, Jiahao Wang, Yepeng Tang, Xuanyu Zheng, Haonan Duan, Hao Lu, Hanming Deng, Lewei Lu. CVPR 2026.

MEMENTO: Teaching LLMs to Manage Their Own Context. Vasilis Kontonis, Yuchen Zeng, Shivam Garg, Lingjiao Chen, Hao Tang, Ziyan Wang, Ahmed Awadallah, Eric Horvitz, John Langford, Dimitris Papailiopoulos. Arxiv 2026.

Escaping the Context Bottleneck: Active Context Curation for LLM Agents via Reinforcement Learning. Xiaozhe Li, Tianyi Lyu, Yizhao Yang, Liang Shan, Siyi Yang, Ligao Zhang, Zhuoyi Huang, Qingwen Liu, Yang Li. Arxiv 2026.

Brief Is Better: Non-Monotonic Chain-of-Thought Budget Effects in Function-Calling Language Agents. Xuan Qi. Arxiv 2026.

R-Capsule: Compressing High-Level Plans for Efficient Large Language Model Reasoning. Hongyu Shan, Mingyang Song, Chang Dai, Di Liang, Han Chen. Arxiv 2025.

LightThinker++: From Reasoning Compression to Memory Management. Yuqi Zhu, Jintian Zhang, Zhenjie Wan, Yujie Luo, Shuofei Qiao, Zhengke Gui, Da Zheng, Lei Liang, Huajun Chen, Ningyu Zhang. Arxiv 2026.

Bridging Modalities, Spanning Time: Structured Memory for Ultra-Long Agentic Video Reasoning. Jiazheng Li, Chi-Hao Wu, Yunze Liu, Kaize Ding, Jundong Li, Chuxu Zhang. Arxiv 2026.

Vinci2: Providing Proactive Assistance in Continuous Egocentric Videos. Gong Sitong, Tianyu Yan, Caixin Kang, Bo Zheng, Xiang Ruan, Huchuan Lu, Kaipeng Zhang, Yoichi Sato, Yifei Huang. Arxiv 2026.

FilmWorld: Agentic Novel-to-Film Generation through Dynamic Cinematic World Modeling. Jialong Zuo, Haotong Zuo, Shiwei Zhang, Xiang Wang, Chen Li, Nong Sang, Changxin Gao, Xiang Bai. Arxiv 2026.

16. Long-form Text Generation
16.1 Planning & Long-Form Writing

Integrating Planning into Single-Turn Long-Form Text Generation. Yi Liang, You Wu, Honglei Zhuang, Li Chen, Jiaming Shen, Yiling Jia, Zhen Qin, Sumit Sanghai, Xuanhui Wang, Carl Yang, Michael Bendersky. Arxiv 2024.

LoGU: Long-form Generation with Uncertainty Expressions. Ruihan Yang, Caiqi Zhang, Zhisong Zhang, Xinting Huang, Sen Yang, Nigel Collier, Dong Yu, Deqing Yang. Arxiv 2024.

Generating Long-form Story Using Dynamic Hierarchical Outlining with Memory-Enhancement. Qianyue Wang, Jinwu Hu, Zhengping Li, Yufeng Wang, daiyuan li, Yu Hu, Mingkui Tan. Arxiv 2024.

A Cognitive Writing Perspective for Constrained Long-Form Text Generation. Kaiyang Wan, Honglin Mu, Rui Hao, Haoran Luo, Tianle Gu, Xiuying Chen. Arxiv 2025.

RAPID: Efficient Retrieval-Augmented Long Text Generation with Writing Planning and Information Discovery. Hongchao Gu, Dexun Li, Kuicai Dong, Hao Zhang, Hang Lv, Hao Wang, Defu Lian, Yong Liu, Enhong Chen. Arxiv 2025.

Beyond Outlining: Heterogeneous Recursive Planning for Adaptive Long-form Writing with Language Models. Ruibin Xiong, Yimeng Chen, Dmitrii Khizbullin, Jürgen Schmidhuber. Arxiv 2025.

Learning to Reason for Long-Form Story Generation. Alexander Gurung, Mirella Lapata. Arxiv 2025.

SuperWriter: Reflection-Driven Long-Form Generation with Large Language Models. Yuhao Wu, Yushi Bai, Zhiqiang Hu, Juanzi Li, Roy Ka-Wei Lee. Arxiv 2025.

StoryWriter: A Multi-Agent Framework for Long Story Generation. Haotian Xia, Hao Peng, Yunjia Qi, Xiaozhi Wang, Bin Xu, Lei Hou, Juanzi Li. Arxiv 2025.

Suri: Multi-constraint Instruction Following for Long-form Text Generation. Chau Minh Pham, Simeng Sun, Mohit Iyyer. Arxiv 2024.

SEED-Story: Multimodal Long Story Generation with Large Language Model. Shuai Yang, Yuying Ge, Yang Li, Yukang Chen, Yixiao Ge, Ying Shan, Yingcong Chen. Arxiv 2024.

LongWriter-V: Enabling Ultra-Long and High-Fidelity Generation in Vision-Language Models. Shangqing Tu, Yucheng Wang, Daniel Zhang-Li, Yushi Bai, Jifan Yu, Yuhao Wu, Lei Hou, Huiqin Liu, Zhiyuan Liu, Bin Xu, Juanzi Li. Arxiv 2025.

LLM×MapReduce-V2: Entropy-Driven Convolutional Test-Time Scaling for Generating Long-Form Articles from Extremely Long Resources. Haoyu Wang, Yujia Fu, Zhu Zhang, Shuo Wang, Zirui Ren, Xiaorong Wang, Zhili Li, Chaoqun He, Bo An, Zhiyuan Liu, Maosong Sun. Arxiv 2025.

LongWriter: Unleashing 10,000+ Word Generation from Long Context LLMs. Yushi Bai, Jiajie Zhang, Xin Lv, Linzhi Zheng, Siqi Zhu, Lei Hou, Yuxiao Dong, Jie Tang, Juanzi Li. Arxiv 2024.

Discrete Diffusion Language Model for Long Text Summarization. Do Huu Dat, Do Duc Anh, Anh Tuan Luu, Wray Buntine. Arxiv 2024.

16.2 Training / Preference / RL for Long Generation

Language Models can Self-Lengthen to Generate Long Texts. Shanghaoran Quan, Tianyi Tang, Bowen Yu, An Yang, Dayiheng Liu, Bofei Gao, Jianhong Tu, Yichang Zhang, Jingren Zhou, Junyang Lin. Arxiv 2024.

LongDPO: Unlock Better Long-form Generation Abilities for LLMs via Critique-augmented Stepwise Information. Bowen Ping, Jiali Zeng, Fandong Meng, Shuo Wang, Jie Zhou, Shanghang Zhang. Arxiv 2025.

Context-Preserving Gradient Modulation for Large Language Models: A Novel Approach to Semantic Consistency in Long-Form Text Generation. Nirola Kobanov, Edmund Weatherstone, Zachary Vanderpoel, Orlando Wetherby. Arxiv 2025.

Writing-RL: Advancing Long-form Writing via Adaptive Curriculum Reinforcement Learning. Xuanyu Lei, Chenliang Li, Yuning Wu, Kaiming Liu, Weizhou Shen, Peng Li, Ming Yan, Ji Zhang, Fei Huang, Yang Liu. Arxiv 2025.

From General to Targeted Rewards: Surpassing GPT-4 in Open-Ended Long-Context Generation. Zhihan Guo, Jiele Wu, Wenqian Cui, Yifei Zhang, Minda Hu, Yufei Wang, Irwin King. Arxiv 2025.

LongWriter-Zero: Mastering Ultra-Long Text Generation via Reinforcement Learning. Yuhao Wu, Yushi Bai, Zhiqiang Hu, Roy Ka-Wei Lee, Juanzi Li. Arxiv 2025.

ACE-RL: Adaptive Constraint-Enhanced Reward for Long-form Generation Reinforcement Learning. Jianghao Chen, Wei Sun, Qixiang Yin, Lingxing Kong, Zhixing Tan, Jiajun Zhang. Arxiv 2025.

CLIPPER: Compression enables long-context synthetic data generation. Chau Minh Pham, Yapei Chang, Mohit Iyyer. Arxiv 2025.

Minimum Tuning to Unlock Long Output from LLMs with High Quality Data as the Key. Yingda Chen, Xingjun Wang, Jintao Huang, Yunlin Mao, Daoze Zhang, Yuze Zhao. Arxiv 2024.

17. Inference Acceleration & Serving
17.1 Speculative & Parallel Decoding

LongSpec: Long-Context Speculative Decoding with Efficient Drafting and Verification. Penghui Yang, Cunxiao Du, Fengzhuo Zhang, Haonan Wang, Tianyu Pang, Chao Du, Bo An. Arxiv 2025.

Long-Context Inference with Retrieval-Augmented Speculative Decoding. Guanzheng Chen, Qilong Feng, Jinjie Ni, Xin Li, Michael Qizhe Shieh. Arxiv 2025.

Efficient Reasoning for LLMs through Speculative Chain-of-Thought. Jikai Wang, Juntao Li, Lijun Wu, Min Zhang. Arxiv 2025.

SpecExtend: A Drop-in Enhancement for Speculative Decoding of Long Sequences. Jungyoub Cha, Hyunjong Kim, Sungzoon Cho. Arxiv 2025.

Mamba Drafters for Speculative Decoding. Daewon Choi, Seunghyuk Oh, Saket Dingliwal, Jihoon Tack, Kyuyoung Kim, Woomin Song, Seojin Kim, Insu Han, Jinwoo Shin, Aram Galstyan, Shubham Katiyar, Sravan Babu Bodapati. Arxiv 2025.

SwiftSpec: Ultra-Low Latency LLM Decoding by Scaling Asynchronous Speculative Decoding. Ziyi Zhang, Ziheng Jiang, Chengquan Jiang, Menghan Yu, Size Zheng, Haibin Lin, Henry Hoffmann, Xin Liu. Arxiv 2025.

Scaling Up, Speeding Up: A Benchmark of Speculative Decoding for Efficient LLM Test-Time Scaling. Shengyin Sun, Yiming Li, Xing Li, Yingzhao Lian, Weizhe Lin, Hui-Ling Zhen, Zhiyuan Yang, Chen Chen, Xianzhi Yu, Mingxuan Yuan, Chen Ma. Arxiv 2025.

ParallelVLM: Lossless Video-LLM Acceleration with Visual Alignment Aware Parallel Speculative Decoding. Quan Kong, Yuhao Shen, Yicheng Ji, Huan Li, Cong Wang. Arxiv 2026.

HIPPO: Accelerating Video Large Language Models Inference via Holistic-aware Parallel Speculative Decoding. Qitan Lv, Tianyu Liu, Wen Wu, Xuenan Xu, Bowen Zhou, Feng Wu, Chao Zhang. Arxiv 2026.

L-MTP: Leap Multi-Token Prediction Beyond Adjacent Context for Large Language Models. Xiaohao Liu, Xiaobo Xia, Weixiang Zhao, Manyi Zhang, Xianzhi Yu, Xiu Su, Shuo Yang, See-Kiong Ng, Tat-Seng Chua. Arxiv 2025.

Self-Distillation for Multi-Token Prediction. Guoliang Zhao, Ruobing Xie, An Wang, Shuaipeng Li, Huaibing Xie, Xingwu Sun. Arxiv 2026.

From Hours to Minutes: Lossless Acceleration of Ultra Long Sequence Generation up to 100K Tokens. Tong Wu, Junzhe Shen, Zixia Jia, Yuxuan Wang, Zilong Zheng. Arxiv 2025.

MagicDec: Breaking the Latency-Throughput Tradeoff for Long Context Generation with Speculative Decoding. Jian Chen, Vashisth Tiwari, Ranajoy Sadhukhan, Zhuoming Chen, Jinyuan Shi, Ian En-Hsu Yen, Beidi Chen. Arxiv 2024.

Speculative Prefill: Turbocharging TTFT with Lightweight and Training-Free Token Importance Estimation. Jingyu Liu, Beidi Chen, Ce Zhang. Arxiv 2025.

QuantSpec: Self-Speculative Decoding with Hierarchical Quantized KV Cache. Rishabh Tiwari, Haocheng Xi, Aditya Tomar, Coleman Hooper, Sehoon Kim, Maxwell Horton, Mahyar Najibi, Michael W. Mahoney, Kurt Keutzer, Amir Gholami. Arxiv 2025.

Radar: Fast Long-Context Decoding for Any Transformer. Yongchang Hao, Mengyao Zhai, Hossein Hajimirsadeghi, Sepidehsadat Hosseini, Frederick Tung. ICLR 2025.

SpeCache: Speculative Key-Value Caching for Efficient Generation of LLMs. Shibo Jie, Yehui Tang, Kai Han, Zhi-Hong Deng, Jing Han. Arxiv 2025.

FocusLLM: Scaling LLM's Context by Parallel Decoding. Zhenyu Li, Yike Zhang, Tengyu Pan, Yutao Sun, Zhichao Duan, Junjie Fang, Rong Han, Zixuan Wang, Jianyong Wang. Arxiv 2024.

Position-Aware Depth Decay Decoding (D3): Boosting Large Language Model Inference Efficiency. Siqi Fan, Xuezhi Fang, Xingrun Xing, Peng Han, Shuo Shang, Yequan Wang. Arxiv 2025.

AdaSkip: Adaptive Sublayer Skipping for Accelerating Long-Context LLM Inference. Zhuomin He, Yizhen Yao, Pengfei Zuo, Bin Gao, Qinya Li, Zhenzhe Zheng, Fan Wu. AAAI 2025.

17.2 Quantization-Aware Long-Context Inference

Rotate, Clip, and Partition: Towards W2A4KV4 Quantization by Integrating Rotation and Learnable Non-uniform Quantizer. Euntae Choi, Sumin Song, Woosang Lim, Sungjoo Yoo. Arxiv 2025.

KVSink: Understanding and Enhancing the Preservation of Attention Sinks in KV Cache Quantization for LLMs. Zunhai Su, Kehong Yuan. COLM 2025.

CaliDrop: KV Cache Compression with Calibration. Yi Su, Quantong Qiu, Yuechi Zhou, Juntao Li, Qingrong Xia, Ping Li, Xinyu Duan, Zhefeng Wang, Min Zhang. Arxiv 2025.

CommVQ: Commutative Vector Quantization for KV Cache Compression. Junyan Li, Yang Zhang, Muhammad Yusuf Hassan, Talha Chafekar, Tianle Cai, Zhile Ren, Pengsheng Guo, Foroozan Karimzadeh, Colorado Reed, Chong Wang, Chuang Gan. Arxiv 2025.

KVmix: Gradient-Based Layer Importance-Aware Mixed-Precision Quantization for KV Cache. Fei Li, Song Liu, Weiguo Wu, Shiqiang Nie, Jinyu Wang. Arxiv 2025.

PM-KVQ: Progressive Mixed-precision KV Cache Quantization for Long-CoT LLMs. Tengxuan Liu, Shiyao Li, Jiayi Yang, Tianchen Zhao, Feng Zhou, Xiaohui Song, Guohao Dai, Shengen Yan, Huazhong Yang, Yu Wang. Arxiv 2025.

SQuat: Subspace-orthogonal KV Cache Quantization. Hao Wang, Ligong Han, Kai Xu, Akash Srivastava. Arxiv 2025.

Cocktail: Chunk-Adaptive Mixed-Precision Quantization for Long-Context LLM Inference. Wei Tao, Bin Zhang, Xiaoyang Qu, Jiguang Wan, Jianzong Wang. DATE 2025.

LogQuant: Log-Distributed 2-Bit Quantization of KV Cache with Superior Accuracy Preservation. Han Chen, Zicong Jiang, Zining Zhang, Bingsheng He, Pingyi Luo, Mian Lu, Yuqiang Chen. ICLR 2025.

A2ATS: Retrieval-Based KV Cache Reduction via Windowed Rotary Position Embedding and Query-Aware Vector Quantization. Junhui He, Junna Xing, Nan Wang, Rui Xu, Shangyu Wu, Peng Zhou, Qiang Liu, Chun Jason Xue, Qingan Li. Arxiv 2025.

KVTuner: Sensitivity-Aware Layer-wise Mixed Precision KV Cache Quantization for Efficient and Nearly Lossless LLM Inference. Xing Li, Zeyu Xing, Yiming Li, Linping Qu, Hui-Ling Zhen, Wulong Liu, Yiwu Yao, Sinno Jialin Pan, Mingxuan Yuan. Arxiv 2025.

AKVQ-VL: Attention-Aware KV Cache Adaptive 2-Bit Quantization for Vision-Language Models. Zunhai Su, Wang Shen, Linge Li, Zhe Chen, Hanyu Wei, Huangqi Yu, Kehong Yuan. Arxiv 2025.

PQCache: Product Quantization-based KVCache for Long Context LLM Inference. Hailin Zhang, Xiaodong Ji, Yilin Chen, Fangcheng Fu, Xupeng Miao, Xiaonan Nie, Weipeng Chen, Bin Cui. Arxiv 2024.

KVarN: Variance-Normalized KV-Cache Quantization Mitigates Error Accumulation in Reasoning Tasks. Lorenz K. Muller, Philippe Bich, Chiara Boretti, Hyun-Min Chang, Jiawei Zhuang, Lukas Cavigelli. Arxiv 2026.

Unlocking Data-free Low-bit Quantization with Matrix Decomposition for KV Cache Compression. Peiyu Liu, Ze-Feng Gao, Wayne Xin Zhao, Yipeng Ma, Tao Wang, Ji-Rong Wen. Arxiv 2024.

ChunkKV: Semantic-Preserving KV Cache Compression for Efficient Long-Context LLM Inference. Xiang Liu, Zhenheng Tang, Peijie Dong, Zeyu Li, Bo Li, Xuming Hu, Xiaowen Chu. Arxiv 2025.

BitDecoding: Unlocking Tensor Cores for Long-Context LLMs Decoding with Low-Bit KV Cache. Dayou Du, Shijie Cao, Jianyi Cheng, Ting Cao, Mao Yang. Arxiv 2025.

Oaken: Fast and Efficient LLM Serving with Online-Offline Hybrid KV Cache Quantization. Minsu Kim, Seongmin Hong, RyeoWook Ko, Soongyu Choi, Hunjong Lee, Junsoo Kim, Joo-Young Kim, Jongse Park. Arxiv 2025.

Lookahead Q-Cache: Achieving More Consistent KV Cache Eviction via Pseudo Query. Yixuan Wang, Shiyu Ji, Yijun Liu, Yuzhuang Xu, Yang Xu, Qingfu Zhu, Wanxiang Che. Arxiv 2025.

TaDA: Training-free recipe for Decoding with Adaptive KV Cache Compression and Mean-centering. Vinay Joshi, Pratik Prabhanjan Brahma, Zicheng Liu, Emad Barsoum. Arxiv 2025.

LeanK: Learnable K Cache Channel Pruning for Efficient Decoding. Yike Zhang, Zhiyuan He, Huiqiang Jiang, Chengruidong Zhang, Yuqing Yang, Jianyong Wang, Lili Qiu. Arxiv 2025.

MadaKV: Adaptive Modality-Perception KV Cache Eviction for Efficient Multimodal Long-Context Inference. Kunxi Li, Zhonghua Jiang, Zhouzhou Shen, Zhaode Wang, Chengfei Lv, Shengyu Zhang, Fan Wu, Fei Wu. Arxiv 2025.

17.3 Prefill & Sparse Attention Acceleration

CritiPrefill: A Segment-wise Criticality-based Approach for Prefilling Acceleration in LLMs. Junlin Lv, Yuan Feng, Xike Xie, Xin Jia, Qirong Peng, Guiming Xie. Arxiv 2024.

Star Attention: Efficient LLM Inference over Long Sequences. Shantanu Acharya, Fei Jia, Boris Ginsburg. Arxiv 2024.

FlexPrefill: A Context-Aware Sparse Attention Mechanism for Efficient Long-Sequence Inference. Xunhao Lai, Jianqiao Lu, Yao Luo, Yiyuan Ma, Xun Zhou. ICLR 2025 Oral.

Progressive Sparse Attention: Algorithm and System Co-design for Efficient Attention in LLM Serving. Qihui Zhou, Peiqi Yin, Pengfei Zuo, James Cheng. Arxiv 2025.

Hardware-Efficient Attention for Fast Decoding. Ted Zadouri, Hubert Strauss, Tri Dao. Arxiv 2025.

UniPrefill: Universal Long-Context Prefill Acceleration via Block-wise Dynamic Sparsification. Qihang Fan, Huaibo Huang, Zhiying Wu, Bingning Wang, Ran He. Arxiv 2026.

MInference 1.0: Accelerating Pre-filling for Long-Context LLMs via Dynamic Sparse Attention. Huiqiang Jiang, Yucheng Li, Chengruidong Zhang, Qianhui Wu, Xufang Luo, Surin Ahn, Zhenhua Han, Amir H. Abdi, Dongsheng Li, Chin-Yew Lin, Yuqing Yang, Lili Qiu. Arxiv 2024.
       

SentenceVAE: Faster, Longer and More Accurate Inference with Next-sentence Prediction for Large Language Models. Hongjun An, Yifan Chen, Xiaozhen Qiao, Zhe Sun, Xuelong Li. Arxiv 2024.

DTRNet: Dynamic Token Routing Network to Reduce Quadratic Costs in Transformers. Aman Sharma, Saeed Najafi, Parsa Farinneya, Benyamin Jamialahmadi, Marzieh S. Tahaei, Yuhe Fan, Mehdi Rezagholizadeh, Boxing Chen, Aref Jafari. Arxiv 2025.

Inference Time Context Sparsity: Illusion or Opportunity? Sahil Joshi, Prithvi Dixit, Agniva Chowdhury, Anshumali Shrivastava, Joseph E. Gonzalez, Ion Stoica, Kumar Krishna Agrawal, Aditya Desai. Arxiv 2026.

SparDA: Sparse Decoupled Attention for Efficient Long-Context LLM Inference. Yaosheng Fu, Guangxuan Xiao, Xin Dong, Song Han, Oreste Villa. Arxiv 2026.

How Much Dense Attention is Necessary? Oracle-Guided Sparse Prefill for Full/GQA Layers in Hybrid Long-Context Models. Hongxing Wang, Harenome Razanajato, Zhen Zhang, Yujie Yuan, Hongsheng Liu. Arxiv 2026.

Predict, Reuse, and Repair: Accelerating Dynamic Sparse Attention for Long-Context LLM Decoding. Tianyu Wang, Gourav Rattihalli, Aditya Dhakal, Junbo Li, Zhiwei Ren, Dejan Milojicic, Longfei Shangguan. Arxiv 2026.

CompactAttention: Accelerating Chunked Prefill with Block-Union KV Selection. Jiwon Song, Dongwon Jo, Beomseok Kang, Jae-Joon Kim. Arxiv 2026.

17.4 System & Serving Optimization

EPIC: Efficient Position-Independent Context Caching for Serving Large Language Models. Junhao Hu, Wenrui Huang, Haoyi Wang, Weidong Wang, Tiancheng Hu, Qin Zhang, Hao Feng, Xusheng Chen, Yizhou Shan, Tao Xie. Arxiv 2024.

BatchLLM: Optimizing Large Batched LLM Inference with Global Prefix Sharing and Throughput-oriented Token Batching. Zhen Zheng, Xin Ji, Taosong Fang, Fanghao Zhou, Chuanjie Liu, Gang Peng. Arxiv 2024.

LServe: Efficient Long-sequence LLM Serving with Unified Sparse Attention. Shang Yang, Junxian Guo, Haotian Tang, Qinghao Hu, Guangxuan Xiao, Jiaming Tang, Yujun Lin, Zhijian Liu, Yao Lu, Song Han. MLSys 2025.

LoopServe: An Adaptive Dual-phase LLM Inference Acceleration System for Multi-Turn Dialogues. Haoyang Li, Zhanchao Xu, Yiming Li, Xuejia Chen, Darian Li, Anxin Tian, Qingfa Xiao, Cheng Deng, Jun Wang, Qing Li, Lei Chen, Mingxuan Yuan. Arxiv 2025.

Online Scheduling for LLM Inference with KV Cache Constraints. Patrick Jaillet, Jiashuo Jiang, Chara Podimata, Zijie Zhou. Arxiv 2025.

FlowKV: A Disaggregated Inference Framework with Low-Latency KV Cache Transfer and Load-Aware Scheduling. Weiqing Li, Guochao Jiang, Xiangyong Ding, Zhangcheng Tao, Chuzhan Hao, Chenfeng Xu, Yuewei Zhang, Hao Wang. Arxiv 2025.

Apt-Serve: Adaptive Request Scheduling on Hybrid Cache for Scalable LLM Inference Serving. Shihong Gao, Xin Zhang, Yanyan Shen, Lei Chen. Arxiv 2025.

CALVO: Cache-Aware LLM Serving for Network-Intensive Inference. Weiye Wang, Chen Chen, Junxue Zhang, Zhusheng Wang, Hui Yuan, Zixuan Guan, Xiaolong Zheng, Qizhen Weng, Yin Chen, Minyi Guo. Arxiv 2026.

TokenDance: Scaling Multi-Agent LLM Serving via Collective KV Cache Sharing. Zhuohang Bian, Feiyang Wu, Chengrui Zhang, Hangcheng Dong, Yun Liang, Youwei Zhuo. Arxiv 2026.

KVServe: Service-Aware KV Cache Compression for Communication-Efficient Disaggregated LLM Serving. Zedong Liu, Xinyang Ma, Dejun Luo, Hairui Zhao, Bing Lu, Wenjing Huang, Yida Gu, Xingchen Liu, Zheng Wei, Jinyang Liu, Dingwen Tao, Guangming Tan. SIGCOMM 2026.

Tutti: Making SSD-Backed KV Cache Practical for Long-Context LLM Serving. Shi Qiu, Yifan Hu, Xintao Wang, Wenhao Zhu, Jianqin Yan, Hao Chen, Kaiqiang Xu, Kai Chen, Yiming Zhang. Arxiv 2026.

Parallel Context Compaction for Long-Horizon LLM Agent Serving. Musa Cim, Burak Topcu, Chita Das, Mahmut Taylan Kandemir. Arxiv 2026.

RedKnot: Efficient Long-Context LLM Serving with Head-Aware KV Reuse and SegPagedAttention. Yang Liu, ZhaoKai Luo, HuaYi Jin, ZhiYong Wang, RuoZhou He, BoYu Wang, Guanjie Chen, Junhao Hu. Arxiv 2026.

18. Benchmarks & Evaluation
18.1 Long-Context LLM Benchmarks

Long Range Arena : A Benchmark for Efficient Transformers. Yi Tay, Mostafa Dehghani, Samira Abnar, Yikang Shen, Dara Bahri, Philip Pham, Jinfeng Rao, Liu Yang, Sebastian Ruder, Donald Metzler. ICLR 2021.

LOT: A Story-Centric Benchmark for Evaluating Chinese Long Text Understanding and Generation. Jian Guan, Zhuoer Feng, Yamei Chen, Ruilin He, Xiaoxi Mao, Changjie Fan, Minlie Huang. TACL 2022.

SCROLLS: Standardized CompaRison Over Long Language Sequences. Uri Shaham, Elad Segal, Maor Ivgi, Avia Efrat, Ori Yoran, Adi Haviv, Ankit Gupta, Wenhan Xiong, Mor Geva, Jonathan Berant, Omer Levy. EMNLP 2022.

MuLD: The Multitask Long Document Benchmark. George Hudson, Noura Al Moubayed. LREC 2022.

Lost in the Middle: How Language Models Use Long Contexts. Nelson F. Liu, Kevin Lin, John Hewitt, Ashwin Paranjape, Michele Bevilacqua, Fabio Petroni, Percy Liang. Arxiv 2023.

L-Eval: Instituting Standardized Evaluation for Long Context Language Models. Chenxin An, Shansan Gong, Ming Zhong, Mukai Li, Jun Zhang, Lingpeng Kong, Xipeng Qiu. Arxiv 2023.

LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding. Yushi Bai, Xin Lv, Jiajie Zhang, Hongchang Lyu, Jiankai Tang, Zhidian Huang, Zhengxiao Du, Xiao Liu, Aohan Zeng, Lei Hou, Yuxiao Dong, Jie Tang, Juanzi Li. Arxiv 2023.

Content Reduction, Surprisal and Information Density Estimation for Long Documents. Shaoxiong Ji, Wei Sun, Pekka Marttinen. Arxiv 2023.

BAMBOO: A Comprehensive Benchmark for Evaluating Long Text Modeling Capacities of Large Language Models. Zican Dong, Tianyi Tang, Junyi Li, Wayne Xin Zhao, Ji-Rong Wen. Arxiv 2023.

Retrieval meets Long Context Large Language Models. Peng Xu, Wei Ping, Xianchao Wu, Lawrence McAfee, Chen Zhu, Zihan Liu, Sandeep Subramanian, Evelina Bakhturina, Mohammad Shoeybi, Bryan Catanzaro. Arxiv 2023.

LooGLE: Long Context Evaluation for Long-Context Language Models. Jiaqi Li, Mengmeng Wang, Zilong Zheng, Muhan Zhang. Arxiv 2023.

The Impact of Reasoning Step Length on Large Language Models. Mingyu Jin, Qinkai Yu, Dong shu, Haiyan Zhao, Wenyue Hua, Yanda Meng, Yongfeng Zhang, Mengnan Du. Arxiv 2024.

DocFinQA: A Long-Context Financial Reasoning Dataset. Varshini Reddy, Rik Koncel-Kedziorski, Viet Dac Lai, Chris Tanner. Arxiv 2024.

LongFin: A Multimodal Document Understanding Model for Long Financial Domain Documents. Ahmed Masry, Amir Hajian. Arxiv 2024.

PROXYQA: An Alternative Framework for Evaluating Long-Form Text Generation with Large Language Models. Haochen Tan, Zhijiang Guo, Zhan Shi, Lu Xu, Zhili Liu, Xiaoguang Li, Yasheng Wang, Lifeng Shang, Qun Liu, Linqi Song. Arxiv 2024.

LongHealth: A Question Answering Benchmark with Long Clinical Documents. Lisa Adams, Felix Busch, Tianyu Han, Jean-Baptiste Excoffier, Matthieu Ortala, Alexander Löser, Hugo JWL. Aerts, Jakob Nikolas Kather, Daniel Truhn, Keno Bressem. Arxiv 2024.

Long-form evaluation of model editing. Domenic Rosati, Robie Gonzales, Jinkun Chen, Xuemin Yu, Melis Erkan, Yahya Kayani, Satya Deepika Chavatapalli, Frank Rudzicz, Hassan Sajjad. Arxiv 2024.

In Search of Needles in a 10M Haystack: Recurrent Memory Finds What LLMs Miss. Yuri Kuratov, Aydar Bulatov, Petr Anokhin, Dmitry Sorokin, Artyom Sorokin, Mikhail Burtsev. Arxiv 2024.

∞Bench: Extending Long Context Evaluation Beyond 100K Tokens. Xinrong Zhang, Yingfa Chen, Shengding Hu, Zihang Xu, Junhao Chen, Moo Khai Hao, Xu Han, Zhen Leng Thai, Shuo Wang, Zhiyuan Liu, Maosong Sun. Arxiv 2024.

Same Task, More Tokens: the Impact of Input Length on the Reasoning Performance of Large Language Models. Mosh Levy, Alon Jacoby, Yoav Goldberg. Arxiv 2024.

Language Models as Science Tutors. Alexis Chevalier, Jiayi Geng, Alexander Wettig, Howard Chen, Sebastian Mizera, Toni Annala, Max Jameson Aragon, Arturo Rodríguez Fanlo, Simon Frieder, Simon Machado, Akshara Prabhakar, Ellie Thieu, Jiachen T. Wang, Zirui Wang, Xindi Wu, Mengzhou Xia, Wenhan Jia, Jiatong Yu, Jun-Jie Zhu, Zhiyong Jason Ren, Sanjeev Arora, Danqi Chen. Arxiv 2024.

Needle in a haystack - pressure testing llms. Kamradt, G. Github 2024.

LV-Eval: A Balanced Long-Context Benchmark with 5 Length Levels Up to 256K. Tao Yuan, Xuefei Ning, Dong Zhou, Zhijie Yang, Shiyao Li, Minghui Zhuang, Zheyue Tan, Zhuyu Yao, Dahua Lin, Boxun Li, Guohao Dai, Shengen Yan, Yu Wang. Arxiv 2024.

Counting-Stars: A Simple, Efficient, and Reasonable Strategy for Evaluating Long-Context Large Language Models. Mingyang Song, Mao Zheng, Xuan Luo. Arxiv 2024.

NovelQA: A Benchmark for Long-Range Novel Question Answering. Cunxiang Wang, Ruoxi Ning, Boqi Pan, Tonghui Wu, Qipeng Guo, Cheng Deng, Guangsheng Bao, Qian Wang, Yue Zhang. Arxiv 2024.

Long-form factuality in large language models. Jerry Wei, Chengrun Yang, Xinying Song, Yifeng Lu, Nathan Hu, Dustin Tran, Daiyi Peng, Ruibo Liu, Da Huang, Cosmo Du, Quoc V. Le. Arxiv 2024.

LUQ: Long-text Uncertainty Quantification for LLMs. JCaiqi Zhang, Fangyu Liu, Marco Basaldella, Nigel Collier. Arxiv 2024.

CLongEval: A Chinese Benchmark for Evaluating Long-Context Large Language Models. Zexuan Qiu, Jingjing Li, Shijue Huang, Wanjun Zhong, Irwin King. Arxiv 2024.

Long-context LLMs Struggle with Long In-context Learning. Tianle Li, Ge Zhang, Quy Duc Do, Xiang Yue, Wenhu Chen. Arxiv 2024.

CLAPNQ: Cohesive Long-form Answers from Passages in Natural Questions for RAG systems. Sara Rosenthal, Avirup Sil, Radu Florian, Salim Roukos. Arxiv 2024.

XL2Bench: A Benchmark for Extremely Long Context Understanding with Long-range Dependencies. Xuanfan Ni, Hengyi Cai, Xiaochi Wei, Shuaiqiang Wang, Dawei Yin, Piji Li. Arxiv 2024.

Never Train from Scratch: Fair Comparison of Long-Sequence Models Requires Data-Driven Priors. Ido Amos, Jonathan Berant, Ankit Gupta. ICLR 2024 Oral.

Ada-LEval: Evaluating long-context LLMs with length-adaptable benchmarks. Chonghua Wang, Haodong Duan, Songyang Zhang, Dahua Lin, Kai Chen. Arxiv 2024.

RULER: What's the Real Context Size of Your Long-Context Language Models?. Cheng-Ping Hsieh, Simeng Sun, Samuel Kriman, Shantanu Acharya, Dima Rekesh, Fei Jia, Boris Ginsburg. Arxiv 2024.

LongEmbed: Extending Embedding Models for Long Context Retrieval. Dawei Zhu, Liang Wang, Nan Yang, Yifan Song, Wenhao Wu, Furu Wei, Sujian Li. Arxiv 2024.

S3Eval: A Synthetic, Scalable, Systematic Evaluation Suite for Large Language Models. Fangyu Lei, Qian Liu, Yiming Huang, Shizhu He, Jun Zhao, Kang Liu. NAACL 2024.

In-Context Learning with Long-Context Models: An In-Depth Exploration. Amanda Bertsch, Maor Ivgi, Uri Alon, Jonathan Berant, Matthew R. Gormley, Graham Neubig. Arxiv 2024.

Many-shot Jailbreaking. Anthropic 2024.

DOLOMITES: Domain-Specific Long-Form Methodical Tasks. Chaitanya Malaviya, Priyanka Agrawal, Kuzman Ganchev, Pranesh Srinivasan, Fantine Huot, Jonathan Berant, Mark Yatskar, Dipanjan Das, Mirella Lapata, Chris Alberti. Arxiv 2024.

Challenges in Deploying Long-Context Transformers: A Theoretical Peak Performance Analysis. Yao Fu. Arxiv 2024.

FinTextQA: A Dataset for Long-form Financial Question Answering. Jian Chen, Peilin Zhou, Yining Hua, Yingxin Loh, Kehui Chen, Ziyuan Li, Bing Zhu, Junwei Liang. Arxiv 2024.

A Multi-Perspective Analysis of Memorization in Large Language Models. Bowen Chen, Namgi Han, Yusuke Miyao. Arxiv 2024.

OLAPH: Improving Factuality in Biomedical Long-form Question Answering. Minbyul Jeong, Hyeon Hwang, Chanwoong Yoon, Taewhoo Lee, Jaewoo Kang. Arxiv 2024.

Can LLMs Solve longer Math Word Problems Better?. Xin Xu, Tong Xiao, Zitong Chao, Zhenya Huang, Can Yang, Yang Wang. Arxiv 2024.

Many-shot In-Context Learning. Rishabh Agarwal, Avi Singh, Lei M. Zhang, Bernd Bohnet, Luis Rosias, Stephanie Chan, Biao Zhang, Ankesh Anand, Zaheer Abbas, Azade Nova, John D. Co-Reyes, Eric Chu, Feryal Behbahani, Aleksandra Faust, Hugo Larochelle. Arxiv 2024.

Long Context is Not Long at All: A Prospector of Long-Dependency Data for Large Language Models. Longze Chen, Ziqiang Liu, Wanwei He, Yunshui Li, Run Luo, Min Yang. Arxiv 2024.

Language Models Need Inductive Biases to Count Inductively. Yingshan Chang, Yonatan Bisk. Arxiv 2024.

Analyzing Temporal Complex Events with Large Language Models? A Benchmark towards Temporal, Long Context Understanding. Zhihan Zhang, Yixin Cao, Chenchen Ye, Yunshan Ma, Lizi Liao, Tat-Seng Chua. Arxiv 2024.

CRAG -- Comprehensive RAG Benchmark. Xiao Yang, Kai Sun, Hao Xin, Yushi Sun, Nikita Bhalla, Xiangsen Chen, Sajal Choudhary, Rongze Daniel Gui, Ziran Will Jiang, Ziyu Jiang, Lingkun Kong, Brian Moran, Jiaqi Wang, Yifan Ethan Xu, An Yan, Chenyu Yang, Eting Yuan, Hanwen Zha, Nan Tang, Lei Chen, Nicolas Scheffer, Yue Liu, Nirav Shah, Rakesh Wanga, Anuj Kumar, Wen-tau Yih, Xin Luna Dong. Arxiv 2024.

BABILong: Testing the Limits of LLMs with Long Context Reasoning-in-a-Haystack. Yuri Kuratov, Aydar Bulatov, Petr Anokhin, Ivan Rodkin, Dmitry Sorokin, Artyom Sorokin, Mikhail Burtsev. Arxiv 2024.

Can Many-Shot In-Context Learning Help Long-Context LLM Judges? See More, Judge Better!. Mingyang Song, Mao Zheng, Xuan Luo. Arxiv 2024.

What Kinds of Tokens Benefit from Distant Text? An Analysis on Long Context Language Modeling. Yutong Hu, Quzhe Huang, Kangcheng Luo, Yansong Feng. Arxiv 2024.

Understanding the RoPE Extensions of Long-Context LLMs: An Attention Perspective. Meizhi Zhong, Chen Zhang, Yikun Lei, Xikai Liu, Yan Gao, Yao Hu, Kehai Chen, Min Zhang. Arxiv 2024.

Can Long-Context Language Models Subsume Retrieval, RAG, SQL, and More?. Jinhyuk Lee, Anthony Chen, Zhuyun Dai, Dheeru Dua, Devendra Singh Sachan, Michael Boratko, Yi Luan, Sébastien M. R. Arnold, Vincent Perot, Siddharth Dalmia, Hexiang Hu, Xudong Lin, Panupong Pasupat, Aida Amini, Jeremy R. Cole, Sebastian Riedel, Iftekhar Naim, Ming-Wei Chang, Kelvin Guu. Arxiv 2024.

Insights into LLM Long-Context Failures: When Transformers Know but Don't Tell. Taiming Lu, Muhan Gao, Kuai Yu, Adam Byerly, Daniel Khashabi. Arxiv 2024.

MedOdyssey: A Medical Domain Benchmark for Long Context Evaluation Up to 200K Tokens. Yongqi Fan, Hongli Sun, Kui Xue, Xiaofan Zhang, Shaoting Zhang, Tong Ruan. Arxiv 2024.

USDC: A Dataset of $\underline{U}$ser $\underline{S}$tance and $\underline{D}$ogmatism in Long $\underline{C}$onversations. Mounika Marreddy, Subba Reddy Oota, Venkata Charan Chinni, Manish Gupta, Lucie Flek. Arxiv 2024.

Found in the Middle: Calibrating Positional Attention Bias Improves Long Context Utilization. Cheng-Yu Hsieh, Yung-Sung Chuang, Chun-Liang Li, Zifeng Wang, Long T. Le, Abhishek Kumar, James Glass, Alexander Ratner, Chen-Yu Lee, Ranjay Krishna, Tomas Pfister. Arxiv 2024.

One Thousand and One Pairs: A "novel" challenge for long-context language models. Marzena Karpinska, Katherine Thai, Kyle Lo, Tanya Goyal, Mohit Iyyer. Arxiv 2024.
       

LongIns: A Challenging Long-context Instruction-based Exam for LLMs. Shawn Gavin, Tuney Zheng, Jiaheng Liu, Quehry Que, Noah Wang, Jian Yang, Chenchen Zhang, Wenhao Huang, Wenhu Chen, Ge Zhang. Arxiv 2024.

Leave No Document Behind: Benchmarking Long-Context LLMs with Extended Multi-Doc QA. Minzheng Wang, Longze Chen, Cheng Fu, Shengyi Liao, Xinghua Zhang, Bingli Wu, Haiyang Yu, Nan Xu, Lei Zhang, Run Luo, Yunshui Li, Min Yang, Fei Huang, Yongbin Li. Arxiv 2024.

VERISCORE: Evaluating the factuality of verifiable claims in long-form text generation. Yixiao Song, Yekyung Kim, Mohit Iyyer. Arxiv 2024.

Is It Really Long Context if All You Need Is Retrieval? Towards Genuinely Difficult Long Context NLP. Omer Goldman, Alon Jacovi, Aviv Slobodkin, Aviya Maimon, Ido Dagan, Reut Tsarfaty. Arxiv 2024.

Summary of a Haystack: A Challenge to Long-Context LLMs and RAG Systems. Philippe Laban, Alexander R. Fabbri, Caiming Xiong, Chien-Sheng Wu. Arxiv 2024.

Entity-Level Sentiment: More than the Sum of Its Parts. Egil Rønningstad, Roman Klinger, Erik Velldal, Lilja Øvrelid. Arxiv 2024.

Evaluating Language Model Context Windows: A "Working Memory" Test and Inference-time Correction. Amanda Dsouza, Christopher Glaze, Changho Shin, Frederic Sala. Arxiv 2024.

RAG vs. Long Context: Examining Frontier Large Language Models for Environmental Review Document Comprehension. Hung Phan, Anurag Acharya, Sarthak Chaturvedi, Shivam Sharma, Mike Parker, Dan Nally, Ali Jannesari, Karl Pazdernik, Mahantesh Halappanavar, Sai Munikoti, Sameera Horawalavithana. Arxiv 2024.

Attribute or Abstain: Large Language Models as Long Document Assistants. Jan Buchmann, Xiao Liu, Iryna Gurevych. Arxiv 2024.

How Well Can a Long Sequence Model Model Long Sequences? Comparing Architechtural Inductive Biases on Long-Context Abilities. Jerry Huang. Arxiv 2024.

DOCBENCH: A Benchmark for Evaluating LLM-based Document Reading Systems. Anni Zou, Wenhao Yu, Hongming Zhang, Kaixin Ma, Deng Cai, Zhuosheng Zhang, Hai Zhao, Dong Yu. Arxiv 2024.

NeedleBench: Can LLMs Do Retrieval and Reasoning in 1 Million Context Window?. Mo Li, Songyang Zhang, Yunxin Liu, Kai Chen. Arxiv 2024.

LongLaMP: A Benchmark for Personalized Long-form Text Generation. Ishita Kumar, Snigdha Viswanathan, Sushrita Yerra, Alireza Salemi, Ryan A. Rossi, Franck Dernoncourt, Hanieh Deilamsalehy, Xiang Chen, Ruiyi Zhang, Shubham Agarwal, Nedim Lipka, Hamed Zamani. Arxiv 2024.

RAG-QA Arena: Evaluating Domain Robustness for Long-form Retrieval Augmented Question Answering. Rujun Han, Yuhao Zhang, Peng Qi, Yumo Xu, Jenyuan Wang, Lan Liu, William Yang Wang, Bonan Min, Vittorio Castelli. Arxiv 2024.

Stress-Testing Long-Context Language Models with Lifelong ICL and Task Haystack. Xiaoyue Xu, Qinyuan Ye, Xiang Ren. Arxiv 2024.
       

WildHallucinations: Evaluating Long-form Factuality in LLMs with Real-World Entity Queries. Wenting Zhao, Tanya Goyal, Yu Ying Chiu, Liwei Jiang, Benjamin Newman, Abhilasha Ravichander, Khyathi Chandu, Ronan Le Bras, Claire Cardie, Yuntian Deng, Yejin Choi. Arxiv 2024.

Retrieval Augmented Generation or Long-Context LLMs? A Comprehensive Study and Hybrid Approach. Zhuowan Li, Cheng Li, Mingyang Zhang, Qiaozhu Mei, Michael Bendersky. Arxiv 2024.

Evaluating Long Range Dependency Handling in Code Generation Models using Multi-Step Key Retrieval. Yannick Assogba, Donghao Ren. Arxiv 2024.

Long Input Benchmark for Russian Analysis. Igor Churin, Murat Apishev, Maria Tikhonova, Denis Shevelev, Aydar Bulatov, Yuri Kuratov, Sergej Averkiev, Alena Fenogenova. Arxiv 2024.

CoverBench: A Challenging Benchmark for Complex Claim Verification. Alon Jacovi, Moran Ambar, Eyal Ben-David, Uri Shaham, Amir Feder, Mor Geva, Dror Marcus, Avi Caciularu. Arxiv 2024.

Multilingual Needle in a Haystack: Investigating Long-Context Behavior of Multilingual Large Language Models. Amey Hengle, Prasoon Bajpai, Soham Dan, Tanmoy Chakraborty. Arxiv 2024.

What are the Essential Factors in Crafting Effective Long Context Multi-Hop Instruction Datasets? Insights and Best Practices. Zhi Chen, Qiguang Chen, Libo Qin, Qipeng Guo, Haijun Lv, Yicheng Zou, Wanxiang Che, Hang Yan, Kai Chen, Dahua Lin. Arxiv 2024.

Retrieval Or Holistic Understanding? Dolce: Differentiate Our Long Context Evaluation Tasks. Zi Yang. Arxiv 2024.

A Controlled Study on Long Context Extension and Generalization in LLMs. Yi Lu, Jing Nathan Yan, Songlin Yang, Justin T. Chiu, Siyu Ren, Fei Yuan, Wenting Zhao, Zhiyong Wu, Alexander M. Rush. Arxiv 2024.

RAD-Bench: Evaluating Large Language Models Capabilities in Retrieval Augmented Dialogues. Tzu-Lin Kuo, Feng-Ting Liao, Mu-Wei Hsieh, Fu-Chieh Chang, Po-Chun Hsu, Da-Shan Shiu. Arxiv 2024.

Fact, Fetch, and Reason: A Unified Evaluation of Retrieval-Augmented Generation. Satyapriya Krishna, Kalpesh Krishna, Anhad Mohananey, Steven Schwarcz, Adam Stambler, Shyam Upadhyay, Manaal Faruqui. Arxiv 2024.

Michelangelo: Long Context Evaluations Beyond Haystacks via Latent Structure Queries. Kiran Vodrahalli, Santiago Ontanon, Nilesh Tripuraneni, Kelvin Xu, Sanil Jain, Rakesh Shivanna, Jeffrey Hui, Nishanth Dikkala, Mehran Kazemi, Bahare Fatemi, Rohan Anil, Ethan Dyer, Siamak Shakeri, Roopali Vij, Harsh Mehta, Vinay Ramasesh, Quoc Le, Ed Chi, Yifeng Lu, Orhan Firat, Angeliki Lazaridou, Jean-Baptiste Lespiau, Nithya Attaluri, Kate Olszewska. Arxiv 2024.

DetectiveQA: Evaluating Long-Context Reasoning on Detective Novels. Zhe Xu, Jiasheng Ye, Xiangyang Liu, Tianxiang Sun, Xiaoran Liu, Qipeng Guo, Linlin Li, Qun Liu, Xuanjing Huang, Xipeng Qiu. Arxiv 2024.

LongCite: Enabling LLMs to Generate Fine-grained Citations in Long-context QA. Jiajie Zhang, Yushi Bai, Xin Lv, Wanjun Gu, Danqing Liu, Minhao Zou, Shulin Cao, Lei Hou, Yuxiao Dong, Ling Feng, Juanzi Li. Arxiv 2024.

HelloBench: Evaluating Long Text Generation Capabilities of Large Language Models. Haoran Que, Feiyu Duan, Liqun He, Yutao Mou, Wangchunshu Zhou, Jiaheng Liu, Wenge Rong, Zekun Moore Wang, Jian Yang, Ge Zhang, Junran Peng, Zhaoxiang Zhang, Songyang Zhang, Kai Chen. Arxiv 2024.

Multilingual Evaluation of Long Context Retrieval and Reasoning. Ameeta Agrawal, Andy Dang, Sina Bagheri Nezhad, Rhitabrat Pokharel, Russell Scheinberg. Arxiv 2024.

L-CiteEval: Do Long-Context Models Truly Leverage Context for Responding? Zecheng Tang, Keyan Zhou, Juntao Li, Baibei Ji, Jianye Hou, Min Zhang. Arxiv 2024.

HELMET: How to Evaluate Long-Context Language Models Effectively and Thoroughly. Howard Yen, Tianyu Gao, Minmin Hou, Ke Ding, Daniel Fleischer, Peter Izasak, Moshe Wasserblat, Danqi Chen. Arxiv 2024.

MathHay: An Automated Benchmark for Long-Context Mathematical Reasoning in LLMs. Lei Wang, Shan Dong, Yuhui Xu, Hanze Dong, Yalu Wang, Amrita Saha, Ee-Peng Lim, Caiming Xiong, Doyen Sahoo. Arxiv 2024.

Hyper-multi-step: The Truth Behind Difficult Long-context Tasks. Yijiong Yu. Arxiv 2024.

Holistic Reasoning with Long-Context LMs: A Benchmark for Database Operations on Massive Textual Data. Seiji Maekawa, Hayate Iso, Nikita Bhutani. Arxiv 2024.

How much do contextualized representations encode long-range context?. Simeng Sun, Cheng-Ping Hsieh. Arxiv 2024.

LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory. Di Wu, Hongwei Wang, Wenhao Yu, Yuwei Zhang, Kai-Wei Chang, Dong Yu. Arxiv 2024.

When Attention Sink Emerges in Language Models: An Empirical View. Xiangming Gu, Tianyu Pang, Chao Du, Qian Liu, Fengzhuo Zhang, Cunxiao Du, Ye Wang, Min Lin. Arxiv 2024.

Distance between Relevant Information Pieces Causes Bias in Long-Context LLMs. Runchu Tian, Yanghao Li, Yuepeng Fu, Siyang Deng, Qinyu Luo, Cheng Qian, Shuo Wang, Xin Cong, Zhong Zhang, Yesai Wu, Yankai Lin, Huadong Wang, Xiaojiang Liu. Arxiv 2024.

ETHIC: Evaluating Large Language Models on Long-Context Tasks with High Information Coverage. Taewhoo Lee, Chanwoong Yoon, Kyochul Jang, Donghyeon Lee, Minju Song, Hyunjae Kim, Jaewoo Kang. Arxiv 2024.

Long2RAG: Evaluating Long-Context & Long-Form Retrieval-Augmented Generation with Key Point Recall. Zehan Qi, Rongwu Xu, Zhijiang Guo, Cunxiang Wang, Hao Zhang, Wei Xu. EMNLP 2024.

Needle Threading: Can LLMs Follow Threads through Near-Million-Scale Haystacks?. Jonathan Roberts, Kai Han, Samuel Albanie. Arxiv 2024.

Retrieval or Global Context Understanding? On Many-Shot In-Context Learning for Long-Context Evaluation. Kaijian Zou, Muhammad Khalifa, Lu Wang. Arxiv 2024.

LIFBench: Evaluating the Instruction Following Performance and Stability of Large Language Models in Long-Context Scenarios. Xiaodong Wu, Minhao Wang, Yichen Liu, Xiaoming Shi, He Yan, Xiangju Lu, Junmin Zhu, Wei Zhang. Arxiv 2024.

A Benchmark for Long-Form Medical Question Answering. Pedram Hosseini, Jessica M. Sin, Bing Ren, Bryceton G. Thomas, Elnaz Nouri, Ali Farahanchi, Saeed Hassanpour. NeurIPS 2024.

DENIAHL: In-Context Features Influence LLM Needle-In-A-Haystack Abilities. Hui Dai, Dan Pechi, Xinyi Yang, Garvit Banga, Raghav Mantri. Arxiv 2024.

LCFO: Long Context and Long Form Output Dataset and Benchmarking. Marta R. Costa-jussà, Pierre Andrews, Mariano Coria Meglioli, Joy Chen, Joe Chuang, David Dale, Christophe Ropers, Alexandre Mourachko, Eduardo Sánchez, Holger Schwenk, Tuan Tran, Arina Turkatenko, Carleigh Wood. Arxiv 2024.

SCBench: A KV Cache-Centric Analysis of Long-Context Methods. Yucheng Li, Huiqiang Jiang, Qianhui Wu, Xufang Luo, Surin Ahn, Chengruidong Zhang, Amir H. Abdi, Dongsheng Li, Jianfeng Gao, Yuqing Yang, Lili Qiu. Arxiv 2024.

LongBench v2: Towards Deeper Understanding and Reasoning on Realistic Long-context Multitasks. Yushi Bai, Shangqing Tu, Jiajie Zhang, Hao Peng, Xiaozhi Wang, Xin Lv, Shulin Cao, Jiazheng Xu, Lei Hou, Yuxiao Dong, Jie Tang, Juanzi Li. Arxiv 2024.

XRAG: eXamining the Core -- Benchmarking Foundational Components in Advanced Retrieval-Augmented Generation. Qianren Mao, Yangyifei Luo, Jinlong Zhang, Hanwen Hao, Zhilong Cao, Xiaolong Wang, Xiao Guan, Zhenting Huang, Weifeng Jiang, Shuyu Guo, Zhentao Han, Qili Zhang, Siyuan Tao, Yujie Liu, Junnan Liu, Zhixing Tan, Jie Sun, Bo Li, Xudong Liu, Richong Zhang, Jianxin Li. Arxiv 2024.

RepoTransBench: A Real-World Benchmark for Repository-Level Code Translation. Yanli Wang, Yanlin Wang, Suiquan Wang, Daya Guo, Jiachi Chen, John Grundy, Xilin Liu, Yuchi Ma, Mingzhi Mao, Hongyu Zhang, Zibin Zheng. Arxiv 2024.

Long Context vs. RAG for LLMs: An Evaluation and Revisits. Xinze Li, Yixin Cao, Yubo Ma, Aixin Sun. Arxiv 2025.

MTRAG: A Multi-Turn Conversational Benchmark for Evaluating Retrieval-Augmented Generation Systems. Yannis Katsis, Sara Rosenthal, Kshitij Fadnis, Chulaka Gunasekara, Young-Suk Lee, Lucian Popa, Vraj Shah, Huaiyu Zhu, Danish Contractor, Marina Danilevsky. Arxiv 2025.

RedStar: Does Scaling Long-CoT Data Unlock Better Slow-Reasoning Systems?. Haotian Xu, Xing Wu, Weinong Wang, Zhongzhi Li, Da Zheng, Boyuan Chen, Yi Hu, Shijia Kang, Jiaming Ji, Yingying Zhang, Zhijiang Guo, Yaodong Yang, Muhan Zhang, Debing Zhang. Arxiv 2025.

LongReason: A Synthetic Long-Context Reasoning Benchmark via Context Expansion. Zhan Ling, Kang Liu, Kai Yan, Yifan Yang, Weijian Lin, Ting-Han Fan, Lingfeng Shen, Zhengyin Du, Jiecao Chen. Arxiv 2025.

Explaining Context Length Scaling and Bounds for Language Models. Jingzhe Shi, Qinwei Ma, Hongyi Liu, Hang Zhao, Jeng-Neng Hwang, Serge Belongie, Lei Li. Arxiv 2025.

Attention Sinks and Outlier Features: A 'Catch, Tag, and Release' Mechanism for Embeddings. Stephen Zhang, Mustafa Khan, Vardan Papyan. Arxiv 2025.

NoLiMa: Long-Context Evaluation Beyond Literal Matching. Ali Modarressi, Hanieh Deilamsalehy, Franck Dernoncourt, Trung Bui, Ryan A. Rossi, Seunghyun Yoon, Hinrich Schütze. Arxiv 2025.

Technical Debt in In-Context Learning: Diminishing Efficiency in Long Context. Taejong Joo, Diego Klabjan. Arxiv 2025.

DebateBench: A Challenging Long Context Reasoning Benchmark For Large Language Models. Utkarsh Tiwari, Aryan Seth, Adi Mukherjee, Kaavya Mer, Kavish, Dhruv Kumar. Arxiv 2025.

CLOVER: A Test Case Generation Benchmark with Coverage, Long-Context, and Verification. Jiacheng Xu, Bo Pang, Jin Qu, Hiroaki Hayashi, Caiming Xiong, Yingbo Zhou. Arxiv 2025.

MIR-Bench: Benchmarking LLM's Long-Context Intelligence via Many-Shot In-Context Inductive Reasoning. Kai Yan, Zhan Ling, Kang Liu, Yifan Yang, Ting-Han Fan, Lingfeng Shen, Zhengyin Du, Jiecao Chen. Arxiv 2025.

LaRA: Benchmarking Retrieval-Augmented Generation and Long-Context LLMs - No Silver Bullet for LC or RAG Routing. Kuan Li, Liwen Zhang, Yong Jiang, Pengjun Xie, Fei Huang, Shuai Wang, Minhao Cheng. Arxiv 2025.

Does RAG Really Perform Bad For Long-Context Processing?. Kun Luo, Zheng Liu, Peitian Zhang, Hongjin Qian, Jun Zhao, Kang Liu. Arxiv 2025.

SQLong: Enhanced NL2SQL for Longer Contexts with LLMs. Dai Quoc Nguyen, Cong Duy Vu Hoang, Duy Vu, Gioacchino Tangari, Thanh Tien Vu, Don Dharmasiri, Yuan-Fang Li, Long Duong. Arxiv 2025.

LongSafety: Evaluating Long-Context Safety of Large Language Models. Yida Lu, Jiale Cheng, Zhexin Zhang, Shiyao Cui, Cunxiang Wang, Xiaotao Gu, Yuxiao Dong, Jie Tang, Hongning Wang, Minlie Huang. Arxiv 2025.

LR2Bench: Evaluating Long-chain Reflective Reasoning Capabilities of Large Language Models via Constraint Satisfaction Problems. Jianghao Chen, Zhenlin Wei, Zhenjiang Ren, Ziyong Li, Jiajun Zhang. Arxiv 2025.

DocPuzzle: A Process-Aware Benchmark for Evaluating Realistic Long-Context Reasoning Capabilities. Tianyi Zhuang, Chuqiao Kuang, Xiaoguang Li, Yihua Teng, Jihao Wu, Yasheng Wang, Lifeng Shang. Arxiv 2025.

U-NIAH: Unified RAG and LLM Evaluation for Long Context Needle-In-A-Haystack. Yunfan Gao, Yun Xiong, Wenlong Wu, Zijing Huang, Bohan Li, Haofen Wang. Arxiv 2025.

CURIE: Evaluating LLMs On Multitask Scientific Long Context Understanding and Reasoning. Hao Cui, Zahra Shamsi, Gowoon Cheon, Xuejian Ma, Shutong Li, Maria Tikhanovskaya, Peter Norgaard, Nayantara Mudur, Martyna Plomecka, Paul Raccuglia, Yasaman Bahri, Victor V. Albert, Pranesh Srinivasan, Haining Pan, Philippe Faist, Brian Rohr, Michael J. Statt, Dan Morris, Drew Purves, Elise Kleeman, Ruth Alcantara, Matthew Abraham, Muqthar Mohammad, Ean Phing VanLee, Chenfei Jiang, Elizabeth Dorfman, Eun-Ah Kim, Michael P Brenner, Viren Jain, Sameera Ponda, Subhashini Venugopalan. Arxiv 2025.

Can LLMs reason over extended multilingual contexts? Towards long-context evaluation beyond retrieval and haystacks. Amey Hengle, Prasoon Bajpai, Soham Dan, Tanmoy Chakraborty. Arxiv 2025.

Too Long, Didn't Model: Decomposing LLM Long-Context Understanding With Novels. Sil Hamilton, Rebecca M. M. Hicke, Matthew Wilkens, David MimnoSil Hamilton, Rebecca M. M. Hicke, Matthew Wilkens, David Mimno. Arxiv 2025.

Longer Context, Deeper Thinking: Uncovering the Role of Long-Context Ability in Reasoning. Wang Yang, Zirui Liu, Hongye Jin, Qingyu Yin, Vipin Chaudhary, Xiaotian Han. Arxiv 2025.

THINK-Bench: Evaluating Thinking Efficiency and Chain-of-Thought Quality of Large Reasoning Models. Zhiyuan Li, Yi Chang, Yuan Wu. Arxiv 2025.

MiniLongBench: The Low-cost Long Context Understanding Benchmark for Large Language Models. Zhongzhan Huang, Guoming Ling, Shanshan Zhong, Hefeng Wu, Liang Lin. ACL 2025.

100-LongBench: Are de facto Long-Context Benchmarks Literally Evaluating Long-Context Ability?. Wang Yang, Hongye Jin, Shaochen Zhong, Song Jiang, Qifan Wang, Vipin Chaudhary, Xiaotian Han. Arxiv 2025.

ExpertLongBench: Benchmarking Language Models on Expert-Level Long-Form Generation Tasks with Structured Checklists. Jie Ruan, Inderjeet Nair, Shuyang Cao, Amy Liu, Sheza Munir, Micah Pollens-Dempsey, Tiffany Chiang, Lucy Kates, Nicholas David, Sihan Chen, Ruxin Yang, Yuqian Yang, Jasmine Gump, Tessa Bialek, Vivek Sankaran, Margo Schlanger, Lu Wang. Arxiv 2025.

LOOM-Scope: a comprehensive and efficient LOng-cOntext Model evaluation framework. Zecheng Tang, Haitian Wang, Quantong Qiu, Baibei Ji, Ruoxi Sun, Keyan Zhou, Juntao Li, Min Zhang. Arxiv 2025.
       

LLMThinkBench: Towards Basic Math Reasoning and Overthinking in Large Language Models. Gaurav Srivastava, Aafiya Hussain, Sriram Srinivasan, Xuan Wang. Arxiv 2025.

NeedleChain: Measuring Intact Long-Context Reasoning Capability of Large Language Models. Hyeonseok Moon, Heuiseok Lim. Arxiv 2025.

PRELUDE: A Benchmark Designed to Require Global Comprehension and Reasoning over Long Contexts. Mo Yu, Tsz Ting Chung, Chulun Zhou, Tong Li, Rui Lu, Jiangnan Li, Liyan Xu, Haoshu Lu, Ning Zhang, Jing Li, Jie Zhou. Arxiv 2025.

OptimalThinkingBench: Evaluating Over and Underthinking in LLMs. Pranjal Aggarwal, Seungone Kim, Jack Lanchantin, Sean Welleck, Jason Weston, Ilia Kulikov, Swarnadeep Saha. Arxiv 2025.

LongReasonArena: A Long Reasoning Benchmark for Large Language Models. Jiayu Ding, Shuming Ma, Lei Cui, Nanning Zheng, Furu Wei. Arxiv 2025.

A Controllable Examination for Long-Context Language Models Yijun Yang, Zeyu Huang, Wenhao Zhu, Zihan Qiu, Fei Yuan, Jeff Z.Pan, Ivan Titov. NeurIPS 2025 Spotlight.

Large Language Models Still Exhibit Bias in Long Text. Wonje Jeung, Dongjae Jeon, Ashkan Yousefpour, Jonghyun Choi. Arxiv 2024.

Evaluating Zero-Shot Long-Context LLM Compression. Chenyu Wang, Yihan Wang. Arxiv 2024.

When Reasoning Meets Compression: Benchmarking Compressed Large Reasoning Models on Complex Reasoning Tasks. Nan Zhang, Yusen Zhang, Prasenjit Mitra, Rui Zhang. Arxiv 2025.

Does quantization affect models' performance on long-context tasks?. Anmol Mekala, Anirudh Atmakuru, Yixiao Song, Marzena Karpinska, Mohit Iyyer. Arxiv 2025.

Rethinking Key-Value Cache Compression Techniques for Large Language Model Serving. Wei Gao, Xinyu Zhou, Peng Sun, Tianwei Zhang, Yonggang Wen. MLSys 2025.

KV Cache Compression, But What Must We Give in Return? A Comprehensive Benchmark of Long Context Capable Approaches. Jiayi Yuan, Hongyi Liu, Shaochen (Henry)Zhong, Yu-Neng Chuang, Songchen Li, Guanchu Wang, Duy Le, Hongye Jin, Vipin Chaudhary, Zhaozhuo Xu, Zirui Liu, Xia Hu. Arxiv 2024.

RepoQA: Evaluating Long Context Code Understanding. Jiawei Liu, Jia Le Tian, Vijay Daita, Yuxiang Wei, Yifeng Ding, Yuhan Katherine Wang, Jun Yang, Lingming Zhang. Arxiv 2024.
       

mGTE: Generalized Long-Context Text Representation and Reranking Models for Multilingual Text Retrieval. Xin Zhang, Yanzhao Zhang, Dingkun Long, Wen Xie, Ziqi Dai, Jialong Tang, Huan Lin, Baosong Yang, Pengjun Xie, Fei Huang, Meishan Zhang, Wenjie Li, Min Zhang. Arxiv 2024.

One ruler to measure them all: Benchmarking multilingual long-context language models. Yekyung Kim, Jenna Russell, Marzena Karpinska, Mohit Iyyer. Arxiv 2025.

The First Drop of Ink: Nonlinear Impact of Misleading Information in Long-Context Reasoning. Muhan Gao, Zih-Ching Chen, Kuan-Hao Huang. ICML 2026.

How Agent Skills Fail under Long Contexts: A White-Box Study in Code Auditing. Yue Xue. Arxiv 2026.

18.2 Long-Context Multimodal & Video Benchmarks

MileBench: Benchmarking MLLMs in Long Context. Dingjie Song, Shunian Chen, Guiming Hardy Chen, Fei Yu, Xiang Wan, Benyou Wang. Arxiv 2024.

Many-Shot In-Context Learning in Multimodal Foundation Models. Yixing Jiang, Jeremy Irvin, Ji Hun Wang, Muhammad Ahmed Chaudhry, Jonathan H. Chen, Andrew Y. Ng. Arxiv 2024.

MLVU: A Comprehensive Benchmark for Multi-Task Long Video Understanding. Junjie Zhou, Yan Shu, Bo Zhao, Boya Wu, Shitao Xiao, Xi Yang, Yongping Xiong, Bo Zhang, Tiejun Huang, Zheng Liu. Arxiv 2024.

Short Film Dataset (SFD): A Benchmark for Story-Level Video Understanding. Ridouane Ghermi, Xi Wang, Vicky Kalogeiton, Ivan Laptev. Arxiv 2024.
       

Multimodal Needle in a Haystack: Benchmarking Long-Context Capability of Multimodal Large Language Models. Hengyi Wang, Haizhou Shi, Shiwei Tan, Weiyi Qin, Wenyuan Wang, Tunyu Zhang, Akshay Nambi, Tanuja Ganu, Hao Wang. Arxiv 2024.

Losing Visual Needles in Image Haystacks: Vision Language Models are Easily Distracted in Short and Long Contexts. Aditya Sharma, Michael Saxon, William Yang Wang. Arxiv 2024.

MMLongBench-Doc: Benchmarking Long-context Document Understanding with Visualizations. Yubo Ma, Yuhang Zang, Liangyu Chen, Meiqi Chen, Yizhu Jiao, Xinze Li, Xinyuan Lu, Ziyu Liu, Yan Ma, Xiaoyi Dong, Pan Zhang, Liangming Pan, Yu-Gang Jiang, Jiaqi Wang, Yixin Cao, Aixin Sun. Arxiv 2024.
       

Stark: Social Long-Term Multi-Modal Conversation with Persona Commonsense Knowledge. Young-Jun Lee, Dokyong Lee, Junyoung Youn, Kyeongjin Oh, Byungsoo Ko, Jonghwan Hyeon, Ho-Jin Choi. Arxiv 2024.
       

SPIQA: A Dataset for Multimodal Question Answering on Scientific Papers. Shraman Pramanick, Rama Chellappa, Subhashini Venugopalan. Arxiv 2024.

LongVideoBench: A Benchmark for Long-context Interleaved Video-Language Understanding. Haoning Wu, Dongxu Li, Bei Chen, Junnan Li. Arxiv 2024.
       

MovieSum: An Abstractive Summarization Dataset for Movie Screenplays. Rohit Saxena, Frank Keller. Arxiv 2024.

M-Longdoc: A Benchmark For Multimodal Super-Long Document Understanding And A Retrieval-Aware Tuning Framework. Yew Ken Chia, Liying Cheng, Hou Pong Chan, Chaoqun Liu, Maojia Song, Sharifah Mahani Aljunied, Soujanya Poria, Lidong Bing. Arxiv 2024.

LongVALE: Vision-Audio-Language-Event Benchmark Towards Time-Aware Omni-Modal Perception of Long Videos. Tiantian Geng, Jinrui Zhang, Qingni Wang, Teng Wang, Jinming Duan, Feng Zheng. Arxiv 2024.

LMAct: A Benchmark for In-Context Imitation Learning with Long Multimodal Demonstrations. Anian Ruoss, Fabio Pardo, Harris Chan, Bonnie Li, Volodymyr Mnih, Tim Genewein. Arxiv 2024.

Neptune: The Long Orbit to Benchmarking Long Video Understanding. Arsha Nagrani, Mingda Zhang, Ramin Mehran, Rachel Hornung, Nitesh Bharadwaj Gundavarapu, Nilpa Jha, Austin Myers, Xingyi Zhou, Boqing Gong, Cordelia Schmid, Mikhail Sirotenko, Yukun Zhu, Tobias Weyand. Arxiv 2024.

VisDoM: Multi-Document QA with Visually Rich Elements Using Multimodal Retrieval-Augmented Generation. Manan Suri, Puneet Mathur, Franck Dernoncourt, Kanika Goswami, Ryan A. Rossi, Dinesh Manocha. Arxiv 2024.

Is Your World Simulator a Good Story Presenter? A Consecutive Events-Based Benchmark for Future Long Video Generation. Yiping Wang, Xuehai He, Kuan Wang, Luyao Ma, Jianwei Yang, Shuohang Wang, Simon Shaolei Du, Yelong Shen. Arxiv 2024.
       

LongDocURL: a Comprehensive Multimodal Long Document Benchmark Integrating Understanding, Reasoning, and Locating. Chao Deng, Jiale Yuan, Pi Bu, Peijie Wang, Zhong-Zhi Li, Jian Xu, Xiao-Hui Li, Yuan Gao, Jun Song, Bo Zheng, Cheng-Lin Liu. Arxiv 2024.

HLV-1K: A Large-scale Hour-Long Video Benchmark for Time-Specific Long Video Understanding. Heqing Zou, Tianze Luo, Guiyang Xie, Victor (Xiao Jie)Zhang, Fengmao Lv, Guangcong Wang, Junyang Chen, Zhuochen Wang, Hansheng Zhang, Huaijian Zhang. Arxiv 2025.

MMDocIR: Benchmarking Multi-Modal Retrieval for Long Documents. Kuicai Dong, Yujing Chang, Xin Deik Goh, Dexun Li, Ruiming Tang, Yong Liu. Arxiv 2025.

EnigmaEval: A Benchmark of Long Multimodal Reasoning Challenges. Clinton J. Wang, Dean Lee, Cristina Menghini, Johannes Mols, Jack Doughty, Adam Khoja, Jayson Lynch, Sean Hendryx, Summer Yue, Dan Hendrycks. Arxiv 2025.

MomentSeeker: A Comprehensive Benchmark and A Strong Baseline For Moment Retrieval Within Long Videos. Huaying Yuan, Jian Ni, Yueze Wang, Junjie Zhou, Zhengyang Liang, Zheng Liu, Zhao Cao, Zhicheng Dou, Ji-Rong Wen. Arxiv 2025.

LVLM-Compress-Bench: Benchmarking the Broader Impact of Large Vision-Language Model Compression. Souvik Kundu, Anahita Bhiwandiwalla, Sungduk Yu, Phillip Howard, Tiep Le, Sharath Nittur Sridhar, David Cobbley, Hao Kang, Vasudev Lal. NAACL 2025.

NeedleInATable: Exploring Long-Context Capability of Large Language Models towards Long-Structured Tables. Lanrui Wang, Mingyu Zheng, Hongyin Tang, Zheng Lin, Yanan Cao, Jingang Wang, Xunliang Cai, Weiping Wang. Arxiv 2025.

LiveLongBench: Tackling Long-Context Understanding for Spoken Texts from Live Streams. Yongxuan Wu, Runyu Chen, Peiyu Liu, Hongjin Qian. Arxiv 2025.

MMLongBench: Benchmarking Long-Context Vision-Language Models Effectively and Thoroughly. Zhaowei Wang, Wenhao Yu, Xiyu Ren, Jipeng Zhang, Yu Zhao, Rohit Saxena, Liang Cheng, Ginny Wong, Simon See, Pasquale Minervini, Yangqiu Song, Mark Steedman. Arxiv 2025.

ScaleLong: A Multi-Timescale Benchmark for Long Video Understanding. David Ma, Huaqing Yuan, Xingjian Wang, Qianbo Zang, Tianci Liu, Xinyang He, Yanbin Wei, Jiawei Guo, Ni Jiahui, Zhenzhu Yang, Meng Cao, Shanghaoran Quan, Yizhi Li, Wangchunshu Zhou, Jiaheng Liu, Wenhao Huang, Ge Zhang, Shiwen Ni, Xiaojie Jin. Arxiv 2025.

LVBench: An Extreme Long Video Understanding Benchmark. Weihan Wang, Zehai He, Wenyi Hong, Yean Cheng, Xiaohan Zhang, Ji Qi, Xiaotao Gu, Shiyu Huang, Bin Xu, Yuxiao Dong, Ming Ding, Jie Tang. ICCV 2025.

MMLongCite: A Benchmark for Evaluating Fidelity of Long-Context Vision-Language Models. Keyan Zhou, Zecheng Tang, Lingfeng Ming, Guanghao Zhou, Qiguang Chen, Dan Qiao, Zheming Yang, Libo Qin, Minghui Qiu, Juntao Li, Min Zhang. Arxiv 2025.

VideoZeroBench: Probing the Limits of Video MLLMs with Spatio-Temporal Evidence Verification. Jiahao Meng, Tan Yue, Qi Xu, Haochen Wang, Zhongwei Ren, Weisong Liu, Yuhao Wang, Renrui Zhang, Yunhai Tong, Haodong Duan. Arxiv 2026.

LongInsightBench: A Comprehensive Benchmark for Evaluating Omni-Modal Models on Human-Centric Long-Video Understanding. ZhaoYang Han, Qihan Lin, Hao Liang, Bowen Chen, Zhou Liu, Wentao Zhang. Arxiv 2025.

Beyond Accuracy: Evaluating Grounded Visual Evidence in Thinking with Images (ViEBench). Xuchen Li, Xuzhao Li, Renjie Pi, Shiyu Hu, Jian Zhao, Jiahui Gao. Arxiv 2026.

StreamingEval: A Unified Evaluation Framework for Streaming Video Understanding. Guowei Tang, Tianwen Qian, Huanran Zheng, Yifei Wang, Xiaoling Wang. Arxiv 2026.

InfiniBench: A Benchmark for Large Multi-Modal Models in Long-Form Movies and TV Shows. Kirolos Ataallah, Eslam Abdelrahman, Mahmoud Ahmed, Chenhui Gou, Khushbu Pahwa, Jian Ding, Mohamed Elhoseiny. Arxiv 2024.

MemLens: Benchmarking Multimodal Long-Term Memory in Large Vision-Language Models. Xiyu Ren, Zhaowei Wang, Yiming Du, Zhongwei Xie, Chi Liu, Xinlin Yang, Haoyue Feng, Wenjun Pan, Tianshi Zheng, Baixuan Xu, Zhengnan Li, Yangqiu Song, Ginny Wong, Simon See. Arxiv 2026.

EGOSTREAM: A Diagnostic Benchmark for Streaming Episodic Memory in Egocentric Vision. Rosario Forte, Giuseppe Lando, Antonino Furnari. Arxiv 2026.

PaSBench-Video: A Streaming Video Benchmark for Proactive Safety Warning. Yusong Zhao, Yuejin Xie, Youliang Yuan, Junjie Hu, Jitian Guo, Yujiu Yang, Pinjia He. Arxiv 2026.

Plan, Watch, Recover: A Benchmark and Architectures for Proactive Procedural Assistance. Kaustav Kundu, Ritvik Shrivastava, Maxim Arap, Nanshu Wang, Xianhui Zhu, Quintin Fettes, Gautam Tiwari, Parth Suresh, Théo Moutakanni, Alejandro Castillejo Munoz, Allen Bolourchi, Pascale Fung, Pinar Donmez, Babak Damavandi, Anuj Kumar, Seungwhan Moon. Arxiv 2026.

SynthDocBench: Controlled Benchmark for Long-Context Visual Document Understanding. Abhigya Verma, Khyati Mahajan, Amit Kumar Saha, Shruthan Radhakrishna, Sagar Davasam, Vikas Yadav, Sai Rajeswar Mudumba. Arxiv 2026.

SLVMBench: Skill Learning from Video Memory. Yudong Yang, Guangzhi Sun, Yixuan Li, Chao Zhang. Arxiv 2026.

18.3 Agentic Long-Horizon Benchmarks

Watching, Reasoning, and Searching: A Video Deep Research Benchmark on Open Web for Agentic Video Reasoning. Chengwen Liu, Xiaomin Yu, Zhuoyue Chang, Zhe Huang, Shuo Zhang, Heng Lian, Kunyi Wang, Rui Xu, Sen Hu, Jianheng Hou, Hao Peng, Chengwei Qin, Xiaobin Hu, Hong Peng, Ronghao Chen, Huacan Wang. Arxiv 2026.

ToolBeHonest: A Multi-level Hallucination Diagnostic Benchmark for Tool-Augmented Large Language Models. Yuxiang Zhang, Jing Chen, Junjie Wang, Yaxin Liu, Cheng Yang, Chufan Shi, Xinyu Zhu, Zihao Lin, Hanwen Wan, Yujiu Yang, Tetsuya Sakai, Tian Feng, Hayato Yamana. Arxiv 2024.

ComplexFuncBench: Exploring Multi-Step and Constrained Function Calling under Long-Context Scenario. Lucen Zhong, Zhengxiao Du, Xiaohan Zhang, Haiyi Hu, Jie Tang. Arxiv 2025.

SwingArena: Competitive Programming Arena for Long-context GitHub Issue Solving. Wendong Xu, Jing Xiong, Chenyang Zhao, Qiujiang Chen, Haoran Wang, Hui Shen, Zhongwei Wan, Jianbo Dai, Taiqiang Wu, He Xiao, Chaofan Tao, Z. Morley Mao, Ying Sheng, Zhijiang Guo, Hongxia Yang, Bei Yu, Lingpeng Kong, Quanquan Gu, Ngai Wong._ Arxiv 2025.

UltraHorizon: Benchmarking Agent Capabilities in Ultra Long-Horizon Scenarios. Haotian Luo, Kaijiang Pan, Bosheng Qin, Yijun Wang, Yubai Yuan, Chufeng Tang, Zhongyi Li, Lei Chen, Wenqi Shao, Yao Teng, Yongqi Zhang, Yuhui Yuan, Maosong Sun, Li Shen. Arxiv 2025.

Spider 2.0: Evaluating Language Models on Real-World Enterprise Text-to-SQL Workflows. Fangyu Lei, Jixuan Chen, Yuxiao Ye, Ruisheng Cao, Dongchan Shin, Hongjin Su, Zhaoqing Suo, Hongcheng Gao, Wenjing Hu, Pengcheng Yin, Victor Zhong, Caiming Xiong, Ruoxi Sun, Qian Liu, Sida Wang, Tao Yu. Arxiv 2024.
       

Evaluating Very Long-Term Conversational Memory of LLM Agents. Adyasha Maharana, Dong-Ho Lee, Sergey Tulyakov, Mohit Bansal, Francesco Barbieri, Yuwei Fang. Arxiv 2024.

GroupMemBench: Benchmarking LLM Agent Memory in Multi-Party Conversations. Jingbo Yang, Kwei-Herng Lai, Xiaowen Wang, Shiyu Chang, Yaar Harari, Evgeniy Gabrilovich. Arxiv 2026.

MemEye: A Visual-Centric Evaluation Framework for Multimodal Agent Memory. Minghao Guo, Qingyue Jiao, Zeru Shi, Yihao Quan, Boxuan Zhang, Danrui Li, Liwei Che, Wujiang Xu, Shilong Liu, Zirui Liu, Mubbasir Kapadia, Vladimir Pavlovic, Jiang Liu, Mengdi Wang, Yiyu Shi, Dimitris N. Metaxas, Ruixiang Tang. Arxiv 2026.

Beyond Static Dialogues: Benchmarking Realistic, Heterogeneous, and Evolving Long-Term Memory. Han Zhang, Zihao Tang, Xin Yu, Xiao Liu, Yeyun Gong, Haizhen Huang, Yan Lu, Weiwei Deng, Feng Sun, Qi Zhang, Hanfang Yang. Arxiv 2026.

H2HMem: A Multimodal Memory Benchmark for Agents in Human-Human Interactions. Shiping Zhu, Yibo Yang, Zhengyang Wang, Tiancheng Shen, Dandan Guo, Ming-Hsuan Yang. Arxiv 2026.

SWE-Marathon: Can Agents Autonomously Complete Ultra-Long-Horizon Software Work? Rishi Desai, Jesse Hu, Joan Cabezas, Neel Harsola, Pratyush Shukla, Roey Ben Chaim, Adnan El Assadi, Omkaar Mukund Kamath, Fenil Faldu, Prannay Hebbar, Jiankai Sun, Yiyuan Li, Pramod Srinivasan, Ishan Gupta, Christopher Settles, Daniel Wang, Derek Chen, Pranav Raja, Albert Liu, Marek Šuppa, Nevasini Sasikumar, Luyang Kong, Erik Quintanilla, Xiangyi Li, Ivan Bercovich, Steven Dillmann. Arxiv 2026.

EvoArena: Tracking Memory Evolution for Robust LLM Agents in Dynamic Environments. Jundong Xu, Qingchuan Li, Jiaying Wu, Yihuai Lan, Shuyue Stella Li, Huichi Zhou, Bowen Jiang, Lei Wang, Jun Wang, Anh Tuan Luu, Caiming Xiong, Hae Won Park, Bryan Hooi, Zhiyuan Hu. Arxiv 2026.

DynamicMem: A Long-Horizon Memory Benchmark in Real-World Settings. Wenya Xie, Shengming Zhou, Zelin Li, Pouya Parsa, Shuang Zhou, Xinheng Ding, Chinmay Arvind, Guanchu Wang, Vladimir Braverman, Ali Payani, Yantao Zheng, Zirui Liu. Arxiv 2026.

GateMem: Benchmarking Memory Governance in Multi-Principal Shared-Memory Agents. Zhe Ren, Yibo Yang, Yimeng Chen, Zijun Zhao, Benshuo Fu, Zhihao Shu, Bingjie Zhang, Yangyang Xu, Dandan Guo, Shuicheng Yan. Arxiv 2026.

StreamMemBench: Streaming Evaluation of Agent Memory for Future-Oriented Assistance. Guanming Liu, Yuqi Ren, Hansu Gu, Peng Zhang, Weihang Wang, Jiahao Liu, Ning Gu, Tun Lu. Arxiv 2026.

ClawBench: Can AI Agents Complete Everyday Online Tasks? Yuxuan Zhang, Yubo Wang, Yipeng Zhu, Penghui Du, Junwen Miao, Xuan Lu, Zhuofeng Li, Xingwei Qu, Zhengkang Guo, Yuanzhe Shen, Dingjie Song, Han Zhou, Tuney Zheng, Xian Wu, Hao Yu, Songcheng Cai, Yi Lu, Yunzhuo Hao, Minyi Lei, Liang Chen, Kai Zou, Huifeng Yin, Wendong Xu, Dongfu Jiang, Ping Nie, Jiaheng Liu, Wenhu Chen, Kelsey R. Allen. Arxiv 2026.

MemOps: Benchmarking Lifecycle Memory Operations in Long-Horizon Conversations. Xixuan Hao, Zeyu Zhang, Zehao Lin, Yihang Sun, Ziliang Guo, Xichong Zhang, Yuxuan Liang, Feiyu Xiong, Zhiyu Li. Arxiv 2026.

AgenticSTS: A Bounded-Memory Testbed for Long-Horizon LLM Agents. Xiangchen Cheng, Yunwei Jiang, Jianwen Sun, Zizhen Li, Chuanhao Li, Xiangcheng Cao, Yihao Liu, Fanrui Zhang, Li Jin, Kaipeng Zhang. Arxiv 2026.

MemSyco-Bench: Benchmarking Sycophancy in Agent Memory. Zhishang Xiang, Zerui Chen, Yunbo Tang, Zhimin Wei, Ruqin Ning, Yujie Lin, Qinggang Zhang, Jinsong Su. Arxiv 2026.

Long-Horizon-Terminal-Bench: Testing the Limits of Agents on Long-Horizon Terminal Tasks with Dense Reward-Based Grading. Zongxia Li, Zhongzhi Li, Yucheng Shi, Ruhan Wang, Junyao Yang, Zhichao Liu, Xiyang Wu, Anhao Li, Yue Yu, Ninghao Liu, Lichao Sun, Haotao Mi, Leowei Liang. Arxiv 2026.

OSWorld2.0: Benchmarking Computer Use Agents on Long-Horizon Real-World Tasks. Mengqi Yuan, Zilong Zhou, Xinzhuang Xiong, Weiming Wu, Jiayang Sun, Jiamin Song, Kaiqian Cui, Bowen Wang, Haoyuan Wu, Yitong Li, Dunjie Lu, Haikong Lu, Qi Zhen, Xinyuan Wang, Jiaqi Deng, Yuhao Yang, et al.. Arxiv 2026.

SWE-INTERACT: Reimagining SWE Benchmarks as User-Driven Long-Horizon Coding Sessions. Mohit Raghavendra, Anisha Gunjal, Aakash Sabharwal, Yunzhong He. Arxiv 2026.

ArbiGraph: Arbitrarily Scalable Verifiable Task Graphs for Evaluating Context Management. Pavel Golikov, Evgenii Opryshko, Gennady Pekhimenko, Mark C. Jeffrey. Arxiv 2026.

DMV-Bench: Diagnosing Long-Horizon Multimodal Agents' Visual Memory with Incidental Cue Injection. Yujin Tang, Chenming Shang, Ruize Xu, Nikhil Singh. Arxiv 2026.

18.4 Long Reasoning / Long Generation Benchmarks

Lost-in-the-Middle in Long-Text Generation: Synthetic Dataset, Evaluation Framework, and Mitigation. Junhao Zhang, Richong Zhang, Fanshuang Kong, Ziyang Miao, Yanhan Ye, Yaowei Zheng. Arxiv 2025.

ExPerT: Effective and Explainable Evaluation of Personalized Long-Form Text Generation. Alireza Salemi, Julian Killingback, Hamed Zamani. Arxiv 2025.

LongProc: Benchmarking Long-Context Language Models on Long Procedural Generation. Xi Ye, Fangcong Yin, Yinghui He, Joie Zhang, Howard Yen, Tianyu Gao, Greg Durrett, Danqi Chen. Arxiv 2025.
       

The FACTS Grounding Leaderboard: Benchmarking LLMs' Ability to Ground Responses to Long-Form Input. Alon Jacovi, Andrew Wang, Chris Alberti, Connie Tao, Jon Lipovetz, Kate Olszewska, Lukas Haas, Michelle Liu, Nate Keating, Adam Bloniarz, Carl Saroufim, Corey Fry, Dror Marcus, Doron Kukliansky, Gaurav Singh Tomar, James Swirhun, Jinwei Xing, Lily Wang, Madhu Gurumurthy, Michael Aaron, Moran Ambar, Rachana Fellinger, Rui Wang, Zizhao Zhang, Sasha Goldshtein, Dipanjan Das. Arxiv 2025.

Beyond Factual Accuracy: Evaluating Coverage of Diverse Factual Information in Long-form Text Generation. Chris Samarinas, Alexander Krubner, Alireza Salemi, Youngwoo Kim, Hamed Zamani. Arxiv 2025.

Ref-Long: Benchmarking the Long-context Referencing Capability of Long-context Language Models. Junjie Wu, Gefei Gu, Yanan Zheng, Dit-Yan Yeung, Arman Cohan. ACL 2025.

Can Large Language Models Detect Errors in Long Chain-of-Thought Reasoning?. Yancheng He, Shilong Li, Jiaheng Liu, Weixun Wang, Xingyuan Bu, Ge Zhang, Zhongyuan Peng, Zhaoxiang Zhang, Zhicheng Zheng, Wenbo Su, Bo Zheng. Arxiv 2025.

THOUGHTTERMINATOR: Benchmarking, Calibrating, and Mitigating Overthinking in Reasoning Models. Xiao Pu, Michael Saxon, Wenyue Hua, William Yang Wang. Arxiv 2025.

LongGenBench: Benchmarking Long-Form Generation in Long Context LLMs. Yuhao Wu, Ming Shan Hee, Zhiqing Hu, Roy Ka-Wei Lee. Arxiv 2024.

[**LongEval: A Comprehensive Analysis of Long-Text Generat

About

📰 Must-read papers and blogs on LLM based Long Context Modeling 🔥

arxiv.org/abs/2503.17407
Topics
agent
awsome-list
benchmark
blogs
compress
evaluation
large-language-models
length-extrapolation
llm
long-context-modeling
long-term-memory
longcot
papers
rag
ssm
survey
transformer
Resources
Readme
MIT license
Contributing
Contributing
Cite this repository
Activity
Stars
2.1k stars
Watchers
61 watching
Forks
101 forks
Report repository
Releases
No releases published
Contributors
24
 (24)
+ 10 contributors
Footer
© 2026 GitHub, Inc.
Footer navigation
Terms
Privacy
Security
Status
Community
Docs
Contact
Manage cookies
Do not share my personal information