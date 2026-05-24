# 💎 AI Virtual Jewelry Try-On Platform

> **AI-powered virtual try-on platform for e-commerce** — users upload a photo and see jewelry (rings, necklaces, bracelets, earrings) realistically placed on their body using MediaPipe body detection + AI image generation.

---

## ✨ What I Built

A full-stack **virtual try-on** system with a **geometry-first pipeline**: MediaPipe detects hand/face/pose landmarks → proprietary algorithms compute precise placement geometry → AI model generates photorealistic results. The platform includes a luxury-themed web UI, REST API, catalog management, and Docker deployment.

---

## 🏗️ Architecture

```
User Photo + Jewelry Selection
        │
   ┌────▼────┐
   │ MediaPipe│── Detect hands, face mesh, pose landmarks
   └────┬────┘
        │
   ┌────▼──────────┐
   │ Geometry Engine│── Compute placement position, size, angle
   └────┬──────────┘   (from real body landmark coordinates)
        │
   ┌────▼──────────┐
   │ AI Refinement  │── AI model generates photorealistic output
   └────┬──────────┘
        │
   ┌────▼────┐
   │ Compositing│── Blend AI output onto original image
   └─────────┘
```

### Project Structure

```
jewelryTryOn__/
├── server.py              # FastAPI server & API endpoints
├── pipeline.py            # Main try-on pipeline orchestrator
├── models.py              # Pydantic data models & schemas
├── config.py              # Configuration settings
│
├── ai_try_on/
│   ├── __init__.py
│   └── ai_tryon.py        # AI try-on engine (stub — proprietary logic removed)
│
├── detection/
│   ├── __init__.py
│   └── body_detector.py   # MediaPipe hand/face/pose detection
│
├── catalog/
│   ├── __init__.py
│   ├── manager.py         # Catalog loading & management
│   ├── rings/             # Ring jewelry catalog
│   ├── bracelets/         # Bracelet jewelry catalog
│   ├── necklaces/         # Necklace jewelry catalog
│   └── earrings/          # Earring jewelry catalog
│
├── utils/
│   ├── __init__.py
│   └── image_utils.py     # Image processing utilities
│
├── templates/index.html   # Web frontend
├── static/css + js        # Frontend assets
├── uploads/               # User uploaded photos
├── output/                # Generated try-on results
│
├── Dockerfile, docker-compose.yml
├── requirements.txt
└── README.md
```

---

## 🔑 Key Technical Challenges Solved

- **Multi-category placement** — Different geometry algorithms for rings (finger landmarks), necklaces (neck/jawline), earrings (earlobe approximation from face mesh), bracelets (wrist detection)
- **Landmark-to-pixel mapping** — Converting normalized MediaPipe coordinates to precise pixel placement with ROI cropping and 4x upscaling for AI visibility
- **Background removal** — GrabCut + Otsu thresholding pipeline for jewelry image preprocessing
- **Category-specific validation** — Verifying the correct body parts are visible before processing
- **Alpha compositing** — Proper transparency handling for jewelry overlay with perspective matching

---

## 🤖 AI Try-On Pipeline

| Step | Description |
|------|-------------|
| Body Detection | MediaPipe detects hand landmarks, face mesh, pose |
| Geometry Computation | Calculate exact placement position, size, rotation angle |
| ROI Extraction | Crop relevant region and upscale 4x for AI |
| Jewelry Preparation | Resize with Lanczos, alpha-blend onto canvas |
| AI Generation | Category-specific prompts for photorealistic output |
| Compositing | Seamless blending of AI output onto original image |

---

## 📖 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Web frontend |
| `GET` | `/api/health` | Health check + engine status |
| `GET` | `/api/catalog` | Full jewelry catalog |
| `POST` | `/api/tryon` | Process virtual try-on |
| `GET` | `/api/tryon/{id}/image` | Get result image |

### Try-On Request

```bash
curl -X POST http://localhost:8000/api/tryon \
  -F "image=@photo.jpg" \
  -F "category=rings" \
  -F "jewelry_id=gold-band" \
  -F "finger=ring"
```

---

## 🛠️ Technology Stack

| Area | Technologies |
|------|-------------|
| **Backend** | Python, FastAPI, Uvicorn, Pydantic |
| **Computer Vision** | OpenCV, MediaPipe (Hands, Face Mesh, Pose), NumPy |
| **AI Integration** | OpenRouter API, Flux.2 Max, prompt engineering |
| **Image Processing** | Alpha compositing, GrabCut segmentation, Lanczos resizing |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript, drag-and-drop upload |
| **DevOps** | Docker, Docker Compose |

---

## ⚙️ Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_API_KEY` | `""` | OpenRouter API key |
| `AI_MODEL` | `black-forest-labs/flux.2-max` | AI model to use |
| `JEWELRY_PORT` | `8000` | Server port |
| `JEWELRY_DEBUG` | `true` | Enable debug mode |

---

## 📄 License

MIT License

---

*Note: This project was built for a company. Proprietary AI integration and geometry algorithms have been replaced with stubs. The architecture, detection pipeline, data models, API design, and frontend are shown to demonstrate engineering capabilities.*
