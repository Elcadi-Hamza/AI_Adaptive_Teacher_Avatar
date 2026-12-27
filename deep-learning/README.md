# P1 — Deep Learning & Speech Processing

## Table of Contents

- [Sprint 1: Setup and Proof of Concept](#sprint-1-setup-and-proof-of-concept)
- [Sprint 2: MVP API Integration](#sprint-2-mvp-api-integration)
  - [Pix2Tex Fine-tuning](#pix2tex-fine-tuning)
- [Sprint 3: Model Publication and Optimization](#sprint-3-model-publication-and-optimization)
  - [Performance Optimization and Multimodal Validation](#performance-optimization-and-multimodal-validation)
- [Sprint 4: Final OCR Benchmark and MVP Integration](#sprint-4-final-ocr-benchmark-and-mvp-integration)
  - [Final OCR Model Selection](#final-ocr-model-selection)
  - [Run the API with Screen2Tex](#run-the-api-with-screen2tex)

## Sprint 1: Setup and Proof of Concept

Implementation and validation of the multimodal perception and speech synthesis modules using pretrained models running locally on CPU.

### Technologies

- Python 3.11
- PyTorch (CPU)
- Pix2Tex — Mathematical Equation Recognition
- Faster-Whisper Base (INT8) — Speech-to-Text
- Piper TTS (SIWIS Medium) — Text-to-Speech

### Sprint 1 Progress

- [x] Python virtual environment setup
- [x] Pix2Tex proof of concept
- [x] Mathematical equation recognition benchmark
- [x] Faster-Whisper proof of concept
- [x] Piper TTS proof of concept
- [ ] Dataset selection
- [ ] Model fine-tuning and evaluation
- [ ] API integration

### Preliminary Results

| Component | Task | Inference Time | Result |
|---|---|---|---|
| Pix2Tex | Image to LaTeX | 1.60 s (avg.) | 5/6 correct |
| Faster-Whisper | Speech to Text | 4.83 s | RTF: 0.70 |
| Piper TTS | Text to Speech | 6.09 s | RTF: 0.88 |

All preliminary tests were performed locally on an Intel Core i5-6300U with 8 GB RAM, without a dedicated GPU.

### Installation

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r deep-learning/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

Download the Piper voice model:

```powershell
python -m piper.download_voices fr_FR-siwis-medium --data-dir deep-learning/models/piper
```

### Run Proofs of Concept

```powershell
python deep-learning/poc/test_pix2tex.py
python deep-learning/poc/benchmark_pix2tex.py
python deep-learning/poc/test_whisper.py
python deep-learning/poc/test_piper.py
```

### Documentation

- [Pix2Tex POC](docs/1-Pix2Tex_proof.png)
- [Pix2Tex Benchmark](docs/2-Pix2Tex_benchmark.png)
- [Faster-Whisper POC](docs/3-FasterWhisper_proof.png)
- [Piper TTS POC](docs/4-PiperTTS_proof.png)
- [Multimodal POC Summary](docs/4b-Multimodal_POC_summary.png)

### Next Steps

Dataset preparation, OCR model adaptation, performance evaluation and integration with the agentic AI pipeline.



## Sprint 2: MVP API Integration

The perception and speech modules are exposed as an
independent FastAPI service running locally on CPU.

### Run the API

```powershell
python -m uvicorn p1_api.main:app --app-dir deep-learning --port 8001
```

Swagger UI: http://localhost:8001/docs

### API Endpoints

| Method | Endpoint | Input | Output |
|---|---|---|---|
| GET | /health | None | JSON |
| POST | /api/perception/ocr | Image file | LaTeX JSON |
| POST | /api/speech/stt | Audio file | Transcription JSON |
| POST | /api/speech/tts | Text JSON | WAV audio |

### Initial API Results

| Module | Processing Time | Status |
|---|---|---|
| OCR - Pix2Tex | 1.032 s | Working |
| STT - Faster-Whisper | 3.709 s | Working |
| TTS - Piper | 8.733 s | Working |

Results obtained from individual local CPU tests.

### Integration Tests

With the API server running:

```powershell
python deep-learning/tests/smoke_test.py
```


### Pix2Tex Fine-tuning

A synthetic dataset of 5,000 mathematical equations was
generated and expanded to 9,000 images through training-only
data augmentation.

The Pix2Tex decoder was fine-tuned on Google Colab GPU,
while the encoder remained frozen.

#### Final Test Results

| Metric | Baseline | Fine-tuned |
|---|---:|---:|
| Exact Match | 59.60% | 67.80% |
| CER | 156.34% | 13.92% |
| CPU Inference | 1.602 s | 1.071 s |

#### OCR Model Configuration

The pretrained model is used by default.

To enable the fine-tuned model:

```powershell
$env:OCR_CHECKPOINT = (Resolve-Path "deep-learning/models/pix2tex/pix2tex_finetuned_best.pth").Path
$env:OCR_MAX_TOKENS = "64"
```

Restart the P1 API after changing the configuration.

#### Limitations

Evaluation was primarily performed on synthetic equations.
Further testing on handwritten and photographed equations
is required before general deployment.



## Sprint 3: Model Publication and Optimization

The fine-tuned Pix2Tex checkpoint is versioned using Git LFS.

### Training Reproduction

- Notebook: [P1_Pix2Tex_Fine_Tuning.ipynb](training/P1_Pix2Tex_Fine_Tuning.ipynb)
- Environment: Google Colab with NVIDIA Tesla T4
- Dataset: 8,000 training, 500 validation and 500 test images
- Training: decoder fine-tuning with frozen encoder
- Epochs: 2
- Batch size: 8
- Learning rate: 5e-5
- Best validation loss: 0.0569

To reproduce the training:

1. Generate, render, augment and prepare the dataset using the scripts in `dataset/`.
2. Compress the `dataset/pix2tex_ready` directory into `pix2tex_ready.zip`, preserving the root directory.
3. Upload the archive to `MyDrive/AI_Adaptive_Teacher_Avatar/`.
4. Open the training notebook in Google Colab.
5. Enable a GPU runtime and execute all cells in order.

The notebook saves the trained checkpoints, training history and learning curves to Google Drive.

To retrieve the published model:

```bash
git lfs install
git lfs pull
```

The pretrained Pix2Tex model remains the default OCR model. The fine-tuned checkpoint can be enabled through the `OCR_CHECKPOINT` environment variable.



### Performance Optimization and Multimodal Validation

#### OCR Error Analysis

An evaluation of 500 validation images identified 146 incorrect predictions with the fine-tuned model using standard preprocessing.

The main error patterns were digit substitutions, missing equality signs, unexpected LaTeX commands and incomplete equations.

#### OCR Preprocessing Optimization

The inference preprocessing was aligned with the image preparation used during training.

| Metric | Baseline | Fine-tuned | Optimized |
|---|---:|---:|---:|
| Exact Match | 62.40% | 70.80% | 84.60% |
| CER | 147.87% | 15.61% | 1.88% |
| CPU Inference | 1.735 s | 1.333 s | 0.497 s |

Results obtained on 500 synthetic validation images.

The pretrained OCR model remains the default because the optimized configuration still shows limitations on the independent POC images.

#### Experimental OCR Configuration

```powershell
$env:OCR_CHECKPOINT = (Resolve-Path "deep-learning/models/pix2tex/pix2tex_finetuned_best.pth").Path
$env:OCR_PREPROCESS = "training"
$env:OCR_MAX_TOKENS = "64"
```

#### Speech Performance

Faster-Whisper was evaluated with different beam sizes using repeated benchmarks.

| Configuration | Warm STT Latency |
|---|---:|
| Beam size 5 — Initial | 3.485 s |
| Beam size 1 | 2.663 s |
| Beam size 5 — Repeated | 2.703 s |

Beam size 5 remains the default because the measured advantage of beam size 1 was not conclusively established.

The beam size can be configured through `STT_BEAM_SIZE`.

Piper achieved a mean warm latency of 0.677 s in the final benchmark.

#### Multimodal Validation

The complete P1 perception and speech pipeline was successfully tested using an equation image, a spoken student question and a simulated teacher response.

| Metric | First Run | Warm Run |
|---|---:|---:|
| OCR | 5.947 s | 3.322 s |
| STT | 10.662 s | 10.349 s |
| TTS | 3.720 s | 3.478 s |
| Total latency | 30.190 s | 17.615 s |

All functional checks passed. The teacher response was predefined, and real agentic integration remains to be validated. Further investigation of multimodal latency and generalization to real-world images is required.

#### Reproduce the Tests

```powershell
python deep-learning/tests/smoke_test.py
python deep-learning/tests/test_multimodal.py
python deep-learning/evaluation/benchmark_speech.py --runs 5 --label baseline
```


## Sprint 4: Final OCR Benchmark and MVP Integration

Three OCR models were evaluated on an external dataset
containing 24 images: 8 digital, 8 photographed and
8 handwritten equations.

### External Benchmark Results

| Configuration | Exact Match | CER | CPU Inference |
|---|---:|---:|---:|
| Pix2Tex Baseline | 8.33% | 577.46% | 4.210 s |
| Pix2Tex Fine-tuned | 16.67% | 72.38% | 2.256 s |
| Pix2Tex Fine-tuned + Cleaning V2 | 33.33% | 30.48% | 1.003 s |
| PP-FormulaNet Original | 37.50% | 53.02% | 1.121 s |
| PP-FormulaNet Cleaned V2 | 70.83% | 4.76% | 0.967 s |
| Pix2Text Cleaned V2 | 70.83% | 10.16% | 1.177 s |
| Pix2Text Original | 79.17% | 6.03% | 1.450 s |

Pix2Text-MFR 1.5 was selected for the MVP because it
achieved the highest exact equation recognition rate.

### OCR Engine Configuration

The API supports two configurable OCR engines:

- `pix2tex`: pretrained or fine-tuned model.
- `pix2text`: recommended MVP model using ONNX CPU.

Pix2Tex remains the default for backward compatibility.

### Pix2Text Installation

Create a separate Python 3.11 environment:

```powershell
py -3.11 -m venv "$env:LOCALAPPDATA\venvs\ai_teacher_ocr_alt"

$altPython = "$env:LOCALAPPDATA\venvs\ai_teacher_ocr_alt\Scripts\python.exe"

& $altPython -m pip install -r deep-learning/requirements-pix2text.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

### Run the MVP API with Pix2Text

```powershell
$env:OCR_ENGINE = "pix2text"
$env:OCR_MAX_TOKENS = "64"

& $altPython -m uvicorn p1_api.main:app --app-dir deep-learning --port 8001
```

All existing API endpoints remain unchanged.

### Multimodal Validation

| Component | Processing Time |
|---|---:|
| OCR | 1.126 s |
| STT | 2.730 s |
| TTS | 1.558 s |
| Total latency | 5.462 s |

Smoke tests passed with both OCR engines.
Multimodal validation passed with Pix2Text using a
simulated teacher response.

### Limitations

The external dataset contains only eight distinct equations
across three image modalities. Handwritten recognition
remains limited to 37.5% exact match with Pix2Text.
Further validation is required on larger unseen datasets.


### Final OCR Model Selection

Screen2Tex Student 104M was selected as the recommended MVP OCR engine following the external benchmark.

- 104.4M parameters, ONNX INT8, CPU inference.
- Exact Match: 91.67% (22/24).
- Digital: 100%, photographed: 100%, handwritten: 75%.
- CER: 2.22%.
- Mean inference latency: 0.989 s.
- Model license: CC BY-NC-SA 4.0 (non-commercial).

Model: https://huggingface.co/wei2hu0/screen2tex-student-104m

The API supports three configurable OCR engines: `screen2tex` (recommended), `pix2text` (alternative), and `pix2tex` (pretrained or fine-tuned experimental model). Pix2Tex remains the default for backward compatibility.

### Run the API with Screen2Tex

Use the environment installed with `requirements-pix2text.txt`.

```powershell
$altPython = "$env:LOCALAPPDATA\venvs\ai_teacher_ocr_alt\Scripts\python.exe"
$env:OCR_ENGINE = "screen2tex"
$env:OCR_MAX_TOKENS = "64"
& $altPython -m uvicorn p1_api.main:app --app-dir deep-learning --port 8001
```

The model weights are automatically downloaded from Hugging Face when no custom model directory is configured.

### Final Multimodal Validation

| Component | Processing Time |
|---|---:|
| OCR | 1.817 s |
| STT | 2.474 s |
| TTS | 0.930 s |
| Total latency | 5.263 s |

All smoke tests and the simulated multimodal test passed. The external OCR benchmark contains eight distinct equations across three modalities; broader generalization and live P2 integration still require validation.