# FaceAuth-Facial-Authentication
A web-based facial authentication system using Python, React, OpenCV and eye-blink liveness detection
# Web-Based Facial Authentication with Liveness Detection

## Project Overview

This project is a web-based facial authentication system designed to provide an additional layer of security using facial recognition and eye-blink-based liveness detection.

The system verifies a registered user's identity by comparing their live webcam image with their previously registered facial data. It also performs eye-blink detection to distinguish a live person from a static photograph.

The project combines a Python-based backend with a React.js frontend to provide an interactive authentication experience.

##  Key Features

- **User Registration:** Register new users and store their facial data.
- **Face Detection:** Detect faces through a webcam using OpenCV.
- **Face Recognition:** Verify users by comparing their live face with registered facial data.
- **Liveness Detection:** Use eye-blink detection to verify that a real person is present.
- **Authentication System:** Authenticate users after successful face and liveness verification.
- **Database Management:** Store user information and facial data using SQLite.
- **Web Interface:** Interactive frontend for registration and login.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Flask | Backend API and authentication logic |
| React.js | Frontend development |
| JavaScript | Frontend functionality |
| OpenCV | Face detection and image processing |
| NumPy | Image and numerical operations |
| SQLite | User data storage |
| HTML & CSS | Web interface design |

##  How It Works

1. **User Registration:** A new user registers with their details and facial data.
2. **Face Detection:** The webcam captures the user's face.
3. **Face Verification:** The captured face is compared with the registered facial data.
4. **Liveness Verification:** The system checks for an eye blink to verify live presence.
5. **Authentication:** The user is authenticated when both face verification and liveness verification are successful.

##  Project Objective

The main objective is to develop a simple and accessible facial authentication system that combines face recognition with eye-blink-based liveness detection to improve the reliability of web-based authentication.

##  Future Improvements

- Deploy the application for access from different devices.
- Improve face recognition accuracy.
- Add stronger anti-spoofing techniques.
- Implement secure cloud-based user data storage.
- Integrate the system with third-party websites.

## Developer

Developed as a project to explore Python, React.js, computer vision, facial recognition, and web-based authentication technologies.
