# ─────────────────────────────────────────────────────────────
# ❶  CONFIGURATION
# ─────────────────────────────────────────────────────────────

# All keywords are used — no slicing. Add more freely.
SEARCH_KEYWORDS = [
    "Machine Learning Engineer",
    "ML Systems Engineer",
    "Deep Learning Engineer",
    "LLM Inference Engineer",
    "AI Research Engineer",
    "GPU Kernel Engineer",
    "CUDA Engineer",
    "HPC Machine Learning",
    "ML Infrastructure Engineer",
    "Applied ML Engineer",
    "NLP Engineer",
    "Speech Recognition Engineer",
    "ASR Engineer",
    "Audio ML Engineer",
    "Computer Vision Engineer",
    "Foundation Model Engineer",
    "Inference Optimization Engineer",
    "Model Deployment Engineer",
    "Research Engineer deep learning",
]

LOCATION   = "United States"
REMOTE_OK  = False   # set True to also pull remote-tagged listings
APPLIED_CSV = "applied.csv"         # your existing tracker export
OUTPUT_CSV  = "new_jobs.csv"

# Pagination: scraper runs until no new results are found.
# This is a hard safety cap per (keyword × board) to avoid infinite loops.
MAX_PAGES_PER_KEYWORD = 20   # Indeed: 10 results/page  → up to 200 results/kw
MAX_LI_PAGES          = 16   # LinkedIn: 25 results/page → up to 400 results/kw

# Delays (seconds). Increase if you hit CAPTCHAs.
DELAYS = {
    "scroll":  (1.2, 3.5),
    "page":    (3.5, 7.0),
    "board":   (5.0, 12.0),
    "keyword": (4.0, 9.0),
}

# ─────────────────────────────────────────────────────────────
# ❷  TITLE FILTERS  (hard yes/no — applied before scoring)
# ─────────────────────────────────────────────────────────────

# At least one of these must appear in the title (case-insensitive)
TITLE_MUST_HAVE_ONE = [
    "machine learning", "ml engineer", "deep learning", "ai engineer",
    "research engineer", "llm", "inference", "nlp", "speech", "asr",
    "audio ml", "hpc", "gpu", "cuda", "kernel", "applied scientist",
    "applied ml", "computer vision", "multimodal", "generative ai",
    "foundation model", "ml systems", "ml infra", "model optim",
    "model deploy", "ml platform",
]

# Any of these → skip immediately
TITLE_HARD_EXCLUDE = [
    "director", "vp ", "vice president", "head of", "chief",
    "intern", "internship", "co-op", "coop",
    "data analyst", "business analyst", "product manager",
    "sales engineer", "solutions engineer", "marketing",
    "customer success", "recruiter", "hr ", "lawyer",
    "accounting", "finance", "legal",
]

# These are only excluded if they appear as standalone words
# (avoids blocking "tech lead" from "ML Tech Lead" etc.)
SENIORITY_SKIP = [
    r"\bstaff\b", r"\blead\b(?! scientist)", r"\bsr\.",
    r"\bsenior staff\b", r"\bprincipal\b", r"\bdistinguished\b",
]

# ─────────────────────────────────────────────────────────────
# ❸  SCORING ENGINE  (0–100)
# ─────────────────────────────────────────────────────────────

SCORE_RULES = [
    (r"\bmachine learning\b",          8,  "ML"),
    (r"\bdeep learning\b",            10,  "DL"),
    (r"\bneural network\b",            6,  "NN"),
    (r"\bllm\b",                      14,  "LLM"),
    (r"\binference\b",                14,  "Inference"),
    (r"\btensorrt\b",                 14,  "TensorRT"),
    (r"\bflashinfer\b",               14,  "FlashInfer"),
    (r"\bflashattention\b",           12,  "FlashAttn"),
    (r"\bquantiz",                    10,  "Quantization"),
    (r"\bmodel optim",                10,  "ModelOptim"),
    (r"\bkv.?cache\b",                10,  "KVCache"),
    (r"\bspeculative decod",          10,  "SpecDecode"),
    (r"\bmodel compression\b",         8,  "Compression"),
    (r"\bvllm\b",                     10,  "vLLM"),
    (r"\btgi\b",                       8,  "TGI"),
    (r"\btriton\b",                   10,  "Triton"),
    (r"\bcuda\b",                     16,  "CUDA"),
    (r"\bkernel\b",                   12,  "Kernel"),
    (r"\bhpc\b",                      12,  "HPC"),
    (r"\bgpu\b",                      10,  "GPU"),
    (r"\bsimd\b",                      8,  "SIMD"),
    (r"\bparallel\b",                  6,  "Parallel"),
    (r"\bnccl\b",                     10,  "NCCL"),
    (r"\bdistributed training\b",      8,  "DistTraining"),
    (r"\bml systems\b",               12,  "MLSystems"),
    (r"\bml infra",                   10,  "MLInfra"),
    (r"\bml platform\b",               8,  "MLPlatform"),
    (r"\bcompile",                     8,  "Compiler"),
    (r"\bxla\b",                       8,  "XLA"),
    (r"\bspeech\b",                   12,  "Speech"),
    (r"\basr\b",                      14,  "ASR"),
    (r"\bwhisper\b",                  10,  "Whisper"),
    (r"\bconformer\b",                10,  "Conformer"),
    (r"\bwav2vec\b",                  10,  "Wav2Vec"),
    (r"\bctc\b",                       8,  "CTC"),
    (r"\baudio\b",                     8,  "Audio"),
    (r"\btts\b",                      10,  "TTS"),
    (r"\bvoice\b",                     8,  "Voice"),
    (r"\bnlp\b",                      10,  "NLP"),
    (r"\btext.to.speech\b",           10,  "TTS"),
    (r"\bspeech.to.text\b",           10,  "STT"),
    (r"\blanguage model\b",            8,  "LM"),
    (r"\btransformer\b",               8,  "Transformer"),
    (r"\bcomputer vision\b",          10,  "CV"),
    (r"\bobject detect",               8,  "ObjDet"),
    (r"\bimage process",               6,  "ImgProc"),
    (r"\bmultimodal\b",               10,  "Multimodal"),
    (r"\bvision.language\b",          10,  "VLM"),
    (r"\bresearch engineer\b",        10,  "ResEng"),
    (r"\bapplied scientist\b",        10,  "AppSci"),
    (r"\bapplied ml\b",               10,  "AppML"),
    (r"\bml engineer\b",               8,  "MLE"),
    (r"\bfoundation model\b",         10,  "FoundModel"),
    (r"\bgenerat",                     6,  "GenAI"),
    (r"\bnew grad\b",                  6,  "NewGrad"),
    (r"\b2026\b",                      6,  "2026"),
    (r"\bentry.?level\b",              4,  "Entry"),
    (r"\buniversity grad\b",           6,  "UniGrad"),
    (r"\bnvidia\b",                   10,  "NVIDIA"),
    (r"\bgoogle\b",                    8,  "Google"),
    (r"\bopenai\b",                   10,  "OpenAI"),
    (r"\banthropics?\b",              10,  "Anthropic"),
    (r"\bmeta\b",                      6,  "Meta"),
    (r"\bapple\b",                     6,  "Apple"),
    (r"\bdeepmind\b",                 10,  "DeepMind"),
    (r"\bmistral\b",                   8,  "Mistral"),
    (r"\bgroq\b",                     10,  "Groq"),
    (r"\bcerebras\b",                 10,  "Cerebras"),
    (r"\btenstorrent\b",              10,  "Tenstorrent"),
    (r"\bcohere\b",                    8,  "Cohere"),
    (r"\bscale ai\b",                  8,  "ScaleAI"),
    (r"\bassemblyai\b",                8,  "AssemblyAI"),
    (r"\bdeeggram\b|\bdeeepgram\b|\bdeepgram\b", 8, "Deepgram"),
    (r"\belevenlabs\b",                8,  "ElevenLabs"),
    (r"\bcartesia\b",                  8,  "Cartesia"),
    (r"\bwaymo\b",                     6,  "Waymo"),
]

# ─────────────────────────────────────────────────────────────
# HEADERS & AGENTS
# ─────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

# ─────────────────────────────────────────────────────────────
# API SLUGS
# ─────────────────────────────────────────────────────────────

GH_SLUGS = [
    ("anthropic","Anthropic"), ("scaleai","Scale AI"), ("groq","Groq"),
    ("cohere","Cohere"), ("imbue","Imbue"), ("adept","Adept"),
    ("perplexityai","Perplexity AI"), ("cognition","Cognition"),
    ("waymo","Waymo"), ("unstructured","Unstructured"),
    ("physicalintelligence","Physical Intelligence"), ("sierra","Sierra"),
    ("coreweave","CoreWeave"), ("lambdalabs","Lambda Labs"),
    ("together","Together AI"), ("descript","Descript"),
    ("replit","Replit"), ("speak","Speak"), ("modal","Modal Labs"),
    ("glean","Glean"), ("hex","Hex"), ("neon","Neon"),
    ("anysphere","Anysphere"), ("mistral","Mistral AI"),
    ("worldcoin","Tools for Humanity"), ("verkada","Verkada"),
    ("osmo","Osmo"), ("recursion","Recursion"),
    ("clarifai","Clarifai"), ("landing-ai","Landing AI"),
    ("tractable","Tractable"), ("comma-ai","comma.ai"),
]

LV_SLUGS = [
    ("assemblyai","AssemblyAI"), ("deepgram","Deepgram"),
    ("elevenlabs","ElevenLabs"), ("cartesia","Cartesia"),
    ("livekit","LiveKit"), ("voiceflow","Voiceflow"),
    ("cresta","Cresta"), ("hive","Hive"),
    ("tenstorrent","Tenstorrent"), ("cerebras","Cerebras"),
    ("sambanova","SambaNova"), ("lightmatter","Lightmatter"),
    ("d-matrix","d-Matrix"), ("exa","Exa"),
    ("weride","WeRide"), ("nuro","Nuro"),
    ("outrider","Outrider"), ("aurora","Aurora"),
    ("torc-robotics","TORC Robotics"), ("kodiak","Kodiak"),
    ("kensho","Kensho"), ("scale","Scale AI (Lever)"),
    ("huggingface","Hugging Face"), ("replicate","Replicate"),
    ("fireworks-ai","Fireworks AI"), ("together-ai","Together AI"),
]

ASHBY_SLUGS = [
    ("openai","OpenAI"), ("xai","xAI"), ("inflection","Inflection AI"),
    ("runway","Runway ML"), ("pika","Pika Labs"), ("luma","Luma AI"),
    ("ideogram","Ideogram"), ("hedra","Hedra"),
    ("playgroundai","Playground AI"), ("prior","Prior Labs"),
    ("imbue","Imbue"), ("12labs","Twelve Labs"),
    ("coreml","Core ML"), ("wordware","Wordware"),
    ("contextual-ai","Contextual AI"), ("atlas-ai","Atlas AI"),
    ("gradient-ai","Gradient AI"), ("baseten","Baseten"),
    ("lightning-ai","Lightning AI"), ("predibase","Predibase"),
    ("berri-ai","BerriAI"), ("llamaindex","LlamaIndex"),
    ("langchain","LangChain"), ("weaviate","Weaviate"),
    ("pinecone","Pinecone"), ("qdrant","Qdrant"),
    ("marqo","Marqo"), ("trychroma","Chroma"),
]