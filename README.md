# 🛰️ Cognitive LEO PNT Framework

> **Next-Generation Position, Navigation, and Timing using Low Earth Orbit Satellites.**

![Python](https://img.shields.io/badge/Python-3.8%2B-blue?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-Waitress-green?style=for-the-badge&logo=flask&logoColor=white)
![Cesium](https://img.shields.io/badge/Frontend-CesiumJS-orange?style=for-the-badge&logo=cesium&logoColor=white)
![Status](https://img.shields.io/badge/Status-Stable-brightgreen?style=for-the-badge)

---

## 🌌 Overview

The **Cognitive LEO PNT Framework** is a state-of-the-art simulation engine designed to redefine how we understand satellite navigation. By leveraging real-time telemetry from **Starlink, OneWeb, Iridium, and Orbcomm**, this system performs high-fidelity position solving using advanced physics modeling and cognitive satellite selection algorithms.

Unlike legacy GPS simulations, this framework dynamically adapts to the orbital environment, selecting the optimal constellation geometry to deliver sub-meter precision (simulated) in challenging environments.

---

## ⚡ Key Intelligence Features

### 🧠 Cognitive Satellite Selection
The logic doesn't just "see" satellites; it **thinks**.
*   **Dynamic filtering** of thousands of LEO objects in real-time.
*   **Geometric Optimization**: Automatically prioritizes high-elevation satellites to minimize DOP (Dilution of Precision).
*   **Constrained Solver**: Uses a **Constrained Weighted Least Squares (cCWILS)** algorithm that binds the solution to the WGS84 ellipsoid, preventing vertical drift.

### 🎯 High-Fidelity Physics Engine
*   **Tropospheric Delay**: Implements the **Saastamoinen Model** to account for atmospheric refraction.
*   **Relativistic Corrections**: Compensates for time dilation effects caused by satellite velocity (Special Relativity) and gravity (General Relativity).
*   **Clock Bias Modeling**: Simulates realistic receiver clock drift and offset recovery.

---

## 🖥️ Immersive Visualization Modes

The frontend provides a rich, 3D interactive experience powered by CesiumJS.

### 🌐 Global View
**See the Big Picture.**
Visualize the entire LEO mega-constellation swarm orbiting the Earth. Watch as the cognitive engine scans thousands of satellites to identify valid signal sources.

![Global View](assets/view_receiver.png)

### 📡 Receiver View
**Focus on the Connection.**
Zoom in to the receiver's perspective. See the "lines of sight" establishing the geometric link between the user and the space segment.

![Receiver View](assets/view_global.png)

### 🏙️ Street View
**Ground Truth.**
Experience the simulation from the user's standing point on the ground, visualizing the satellites passing overhead against the local terrain.

![Street View](assets/view_street.png)

---

## 🚀 Deployment & Security

Built for production-grade reliability using **Waitress** WSGI.

### Prerequisites
*   Python 3.8+
*   `pip` package manager

### Installation

```bash
git clone https://github.com/yourusername/cognitive-leo-pnt.git
cd cognitive-leo-pnt
pip install -r requirements.txt
```

### Running the System (Production Mode)

We utilize a secure, production-ready server stack.

```bash
python -m backend.app
```
> *Output: "Starting Production Server (Waitress) on port 5001..."*

Navigate to **[http://localhost:5001](http://localhost:5001)** to launch the mission control center.

---

## 📂 Modular Architecture

The system is engineered for scalability:

*   `backend/gnss_math.py`: **The Physics Core**. Contains the raw mathematical models for orbital mechanics and signal propagation.
*   `backend/tle_manager.py`: **The Data Pipeline**. Manages async fetching and caching of NORAD TLE data.
*   `backend/routes.py`: **The API Layer**. Handles cognitive logical switching and frontend communication.
*   `assets/`: UI resources and visualizations.

---

<p align="center">
  <i>Simulating the Future of Navigation.</i>
</p>
