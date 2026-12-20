## P1 — Deep Learning & Speech Processing

### Sprint 1 — Setup & Proof of Concept

Implementation and validation of the multimodal perception and speech synthesis modules using pretrained models running locally on CPU.

### Technologies

- Python 3.11
- PyTorch (CPU)
- Pix2Tex — Mathematical Equation Recognition
- Faster-Whisper Base (INT8) — Speech-to-Text
- Piper TTS (SIWIS Medium) — Text-to-Speech

### Current Progress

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



## Sprint 2 — MVP API Integration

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


## Sprint 2 — Pix2Tex Fine-tuning

A synthetic dataset of 5,000 mathematical equations was
generated and expanded to 9,000 images through training-only
data augmentation.

The Pix2Tex decoder was fine-tuned on Google Colab GPU,
while the encoder remained frozen.

### Final Test Results

| Metric | Baseline | Fine-tuned |
|---|---:|---:|
| Exact Match | 59.60% | 67.80% |
| CER | 156.34% | 13.92% |
| CPU Inference | 1.602 s | 1.071 s |

### OCR Model Configuration

The pretrained model is used by default.

To enable the fine-tuned model:

```powershell
$env:OCR_CHECKPOINT = (Resolve-Path "deep-learning/models/pix2tex/pix2tex_finetuned_best.pth").Path
$env:OCR_MAX_TOKENS = "64"
```

Restart the P1 API after changing the configuration.

### Limitations

Evaluation was primarily performed on synthetic equations.
Further testing on handwritten and photographed equations
is required before general deployment.



## Sprint 3 — Model Publication & Reproducibility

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