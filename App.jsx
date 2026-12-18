
import { useEffect, useRef, useState } from "react";

const API = "http://localhost:5000";

export default function App() {
  const [page, setPage] = useState("home");
  const [user, setUser] = useState(null);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [cameraOn, setCameraOn] = useState(false);
  const [consent, setConsent] = useState(false);
  const [images, setImages] = useState([]);
  const [enrollmentStatus, setEnrollmentStatus] = useState("");
  const [recognitionResult, setRecognitionResult] = useState(null);
  const [livenessResult, setLivenessResult] = useState(null);
  const [challenge, setChallenge] = useState(false);

  const videoRef = useRef(null);
  const streamRef = useRef(null);

  useEffect(() => {
    checkLogin();
    return () => stopCamera();
  }, []);

  useEffect(() => {
    if (videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [cameraOn]);

  async function request(url, options = {}) {
    const response = await fetch(`${API}${url}`, {
      ...options,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || data.message || "Request failed");
    }

    return data;
  }

  async function checkLogin() {
    try {
      const data = await request("/api/me");
      setUser(data.user || data);
      setPage("dashboard");
    } catch {
      setUser(null);
    }
  }

  async function register(e) {
    e.preventDefault();
    setLoading(true);
    setMessage("");

    try {
      await request("/api/register", {
        method: "POST",
        body: JSON.stringify({ name, email, password }),
      });

      setMessage("Registration successful. Please login.");
      setPage("login");
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function login(e) {
    e.preventDefault();
    setLoading(true);
    setMessage("");

    try {
      const data = await request("/api/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });

      setUser(data.user || { name, email });
      setPage("dashboard");
      setMessage("Login successful.");
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function logout() {
    stopCamera();

    try {
      await request("/api/logout", { method: "POST" });
    } catch {
      // Clear local state even if logout request fails.
    }

    setUser(null);
    setImages([]);
    setConsent(false);
    setRecognitionResult(null);
    setLivenessResult(null);
    setChallenge(false);
    setPage("home");
    setMessage("Logged out.");
  }

  async function startCamera() {
    try {
      setMessage("");

      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });

      streamRef.current = stream;
      setCameraOn(true);
    } catch {
      setMessage("Camera access denied or camera unavailable.");
    }
  }

  function stopCamera() {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    setCameraOn(false);
    setChallenge(false);
  }

  function captureImage() {
    const video = videoRef.current;

    if (!video || !video.videoWidth) {
      throw new Error("Camera is not ready.");
    }

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    canvas.getContext("2d").drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );

    return canvas.toDataURL("image/jpeg", 0.7);
  }

  function captureSample() {
    try {
      if (images.length >= 10) {
        setMessage("Maximum 10 samples allowed.");
        return;
      }

      const image = captureImage();
      setImages((previous) => [...previous, image]);
      setMessage(`Sample captured: ${images.length + 1}`);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function detectFace() {
    try {
      setLoading(true);
      const image = captureImage();

      const data = await request("/api/face-detect", {
        method: "POST",
        body: JSON.stringify({ image }),
      });

      setMessage(data.message);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function recognizeFace() {
    try {
      setLoading(true);
      setRecognitionResult(null);

      const image = captureImage();

      const data = await request("/api/face-recognize", {
        method: "POST",
        body: JSON.stringify({ image }),
      });

      setRecognitionResult(data);
      setMessage(data.message);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function enrollFace() {
    if (!consent) {
      setMessage("Please provide consent before enrollment.");
      return;
    }

    if (images.length < 3) {
      setMessage("Capture at least 3 face samples.");
      return;
    }

    try {
      setLoading(true);

      const data = await request("/api/face-enroll", {
        method: "POST",
        body: JSON.stringify({
          consent: true,
          images,
        }),
      });

      setEnrollmentStatus(data.message);
      setImages([]);
      setConsent(false);
      setMessage(`${data.message}. Samples saved: ${data.samples_saved}`);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function deleteEnrollment() {
    if (!window.confirm("Delete your enrolled face samples?")) return;

    try {
      setLoading(true);

      const data = await request("/api/face-enroll", {
        method: "DELETE",
      });

      setEnrollmentStatus("");
      setImages([]);
      setConsent(false);
      setRecognitionResult(null);
      setMessage(data.message);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function startLivenessCheck() {
    try {
      if (!cameraOn) {
        setMessage("Start the camera first.");
        return;
      }

      setLoading(true);
      setLivenessResult(null);

      await request("/api/liveness-challenge");

      setChallenge(true);
      setMessage("Please blink your eyes once, then click Check Blink.");
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  async function submitLivenessCheck() {
    if (!challenge || !cameraOn) {
      setMessage("Start the liveness check first.");
      return;
    }

    try {
      setLoading(true);
      setLivenessResult(null);
      setMessage("Capturing camera frames. Please blink now.");

      const capturedFrames = [];

      for (let i = 0; i < 20; i++) {
        capturedFrames.push(captureImage());
        await new Promise((resolve) => setTimeout(resolve, 150));
      }

      const data = await request("/api/liveness-check", {
        method: "POST",
        body: JSON.stringify({
          images: capturedFrames,
        }),
      });

      setLivenessResult(data);
      setChallenge(false);
      setMessage(data.message);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-vh-100 bg-light">
      <nav className="navbar navbar-dark bg-dark px-4">
        <span
          className="navbar-brand fw-bold"
          style={{ cursor: "pointer" }}
          onClick={() => setPage(user ? "dashboard" : "home")}
        >
          FaceAuth
        </span>

        <div className="d-flex gap-2">
          {!user ? (
            <>
              <button
                className="btn btn-outline-light"
                onClick={() => { setPage("login"); setMessage(""); }}
              >
                Login
              </button>
              <button
                className="btn btn-primary"
                onClick={() => { setPage("register"); setMessage(""); }}
              >
                Register
              </button>
            </>
          ) : (
            <button className="btn btn-danger" onClick={logout}>
              Logout
            </button>
          )}
        </div>
      </nav>

      <main className="container py-5">
        {message && <div className="alert alert-info">{message}</div>}

        {page === "home" && (
          <div className="text-center py-5">
            <h1 className="display-4 fw-bold">
              Web-Based Facial Authentication
            </h1>
            <p className="lead mt-3">
              Facial recognition project using Python and React.
            </p>
            <button
              className="btn btn-primary btn-lg mt-3"
              onClick={() => setPage("register")}
            >
              Get Started
            </button>
          </div>
        )}

        {page === "register" && (
          <div className="card shadow p-4 mx-auto" style={{ maxWidth: 450 }}>
            <h2 className="mb-4">Create Account</h2>
            <form onSubmit={register}>
              <input
                className="form-control mb-3"
                placeholder="Full name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
              <input
                className="form-control mb-3"
                type="email"
                placeholder="Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
              <input
                className="form-control mb-3"
                type="password"
                placeholder="Password (minimum 8 characters)"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={8}
                required
              />
              <button className="btn btn-primary w-100" disabled={loading}>
                {loading ? "Please wait..." : "Register"}
              </button>
            </form>
            <p className="mt-3 mb-0">
              Already registered?{" "}
              <button className="btn btn-link p-0" onClick={() => setPage("login")}>
                Login
              </button>
            </p>
          </div>
        )}

        {page === "login" && (
          <div className="card shadow p-4 mx-auto" style={{ maxWidth: 450 }}>
            <h2 className="mb-4">Login</h2>
            <form onSubmit={login}>
              <input
                className="form-control mb-3"
                type="email"
                placeholder="Email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
              <input
                className="form-control mb-3"
                type="password"
                placeholder="Password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              <button className="btn btn-primary w-100" disabled={loading}>
                {loading ? "Please wait..." : "Login"}
              </button>
            </form>
            <p className="mt-3 mb-0">
              New user?{" "}
              <button className="btn btn-link p-0" onClick={() => setPage("register")}>
                Register
              </button>
            </p>
          </div>
        )}

        {page === "dashboard" && (
          <>
            <h2 className="fw-bold">Dashboard</h2>
            <p>Welcome, {user?.name || user?.email || "User"}!</p>

            <div className="card shadow-sm p-4 mt-4">
              <h4>Webcam</h4>
              <p className="text-muted">
                Start your camera before detecting or recognizing your face.
              </p>

              {cameraOn && (
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="img-fluid rounded mb-3"
                  style={{ maxWidth: 500, background: "#222" }}
                />
              )}

              <div className="d-flex flex-wrap gap-2">
                {!cameraOn ? (
                  <button className="btn btn-primary" onClick={startCamera}>
                    Start Camera
                  </button>
                ) : (
                  <>
                    <button
                      className="btn btn-success"
                      onClick={detectFace}
                      disabled={loading}
                    >
                      Detect Face
                    </button>
                    <button
                      className="btn btn-info"
                      onClick={recognizeFace}
                      disabled={loading}
                    >
                      Recognize Face
                    </button>
                    <button className="btn btn-secondary" onClick={stopCamera}>
                      Stop Camera
                    </button>
                  </>
                )}
              </div>

              {recognitionResult && (
                <div className={`alert mt-3 mb-0 ${recognitionResult.recognized ? "alert-success" : "alert-warning"}`}>
                  <h5>
                    {recognitionResult.recognized
                      ? "Face matched"
                      : "Face not matched"}
                  </h5>
                  <p className="mb-0">
                    LBPH distance: {recognitionResult.confidence}
                  </p>
                  <small>
                    This result is a prototype comparison, not proof of identity.
                  </small>
                </div>
              )}
            </div>

            <div className="card shadow-sm p-4 mt-4">
              <h4>Eye Blink Liveness Check</h4>
              <p className="text-muted">
                Blink your eyes once while the camera captures a short sequence.
              </p>

              <div className="alert alert-warning">
                This basic OpenCV eye-detection demo is not reliable proof
                that a camera feed is genuine.
              </div>

              <div className="d-flex flex-wrap gap-2">
                <button
                  className="btn btn-primary"
                  onClick={startLivenessCheck}
                  disabled={!cameraOn || loading}
                >
                  Start Liveness Check
                </button>

                <button
                  className="btn btn-success"
                  onClick={submitLivenessCheck}
                  disabled={!challenge || loading}
                >
                  {loading ? "Checking..." : "Check Blink"}
                </button>
              </div>

              {challenge && (
                <div className="alert alert-info mt-3">
                  <h5>Instruction</h5>
                  <p className="mb-0 fw-bold">Please blink your eyes once.</p>
                </div>
              )}

              {livenessResult && (
                <div className={`alert mt-3 mb-0 ${livenessResult.liveness_passed ? "alert-success" : "alert-warning"}`}>
                  <h5>
                    {livenessResult.liveness_passed
                      ? "Blink Detected"
                      : "Blink Not Detected"}
                  </h5>
                  <p className="mb-0">{livenessResult.message}</p>
                </div>
              )}
            </div>

            <div className="card shadow-sm p-4 mt-4">
              <h4>Face Enrollment</h4>
              <p className="text-muted">
                Capture 3–10 samples to create your recognition profile.
              </p>

              <div className="alert alert-warning">
                Face samples are sensitive biometric data stored by this local prototype.
                Only enroll with your informed consent.
              </div>

              <div className="form-check mb-3">
                <input
                  className="form-check-input"
                  type="checkbox"
                  id="faceConsent"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                />
                <label className="form-check-label" htmlFor="faceConsent">
                  I consent to capturing and storing my face samples for this project.
                </label>
              </div>

              <p className="fw-semibold">Samples captured: {images.length}/10</p>

              <div className="progress mb-3" style={{ height: 10 }}>
                <div
                  className="progress-bar"
                  style={{ width: `${images.length * 10}%` }}
                />
              </div>

              <div className="d-flex flex-wrap gap-2">
                <button
                  className="btn btn-primary"
                  onClick={captureSample}
                  disabled={!cameraOn || images.length >= 10}
                >
                  Capture Sample
                </button>

                <button
                  className="btn btn-success"
                  onClick={enrollFace}
                  disabled={loading || images.length < 3 || !consent}
                >
                  {loading ? "Saving..." : "Enroll Face"}
                </button>

                <button
                  className="btn btn-outline-secondary"
                  onClick={() => setImages([])}
                  disabled={images.length === 0}
                >
                  Clear Samples
                </button>

                <button
                  className="btn btn-outline-danger"
                  onClick={deleteEnrollment}
                  disabled={loading}
                >
                  Delete Enrolled Face
                </button>
              </div>

              {enrollmentStatus && (
                <div className="alert alert-success mt-3 mb-0">
                  {enrollmentStatus}
                </div>
              )}
            </div>
          </>
        )}
      </main>
    </div>
  );
}



