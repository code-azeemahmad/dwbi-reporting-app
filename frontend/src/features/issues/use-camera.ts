import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type RefObject,
} from "react";

import {
  CameraError,
  closeCamera,
  openCamera,
  startRecording,
  takePhoto,
  type CameraProblem,
  type Facing,
  type Recording,
} from "./camera-capture";

/**
 * Camera lifecycle for the camera screen. The camera is on only while the screen is mounted
 * and visible: it is released on close, on page change and when the teacher switches apps.
 */
export function useCamera(
  videoRef: RefObject<HTMLVideoElement | null>,
  onCapture: (file: File) => void,
) {
  const streamRef = useRef<MediaStream | null>(null);
  const recordingRef = useRef<Recording | null>(null);
  const afterRecording = useRef<(() => void) | null>(null);
  const [facing, setFacing] = useState<Facing>("environment");
  const [visible, setVisible] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [ready, setReady] = useState(false);
  const [hasSound, setHasSound] = useState(true);
  const [recording, setRecording] = useState(false);
  const [problem, setProblem] = useState<CameraProblem | null>(null);

  useEffect(() => {
    const update = () => setVisible(!document.hidden);
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);

  useEffect(() => {
    if (!visible) return;
    let active = true;
    openCamera(facing)
      .then((stream) => {
        // Closed while the permission prompt was open.
        if (!active) return closeCamera(stream);
        streamRef.current = stream;
        setHasSound(stream.getAudioTracks().length > 0);
        setProblem(null);
        // Another app (or a phone call) took the camera while this screen is open.
        stream.getVideoTracks()[0]?.addEventListener("ended", () => {
          if (active) setProblem("busy");
        });
        if (videoRef.current) videoRef.current.srcObject = stream;
      })
      .catch((error: unknown) => {
        if (active)
          setProblem(error instanceof CameraError ? error.problem : "unknown");
      });
    return () => {
      active = false;
      setReady(false);
      closeCamera(streamRef.current);
      streamRef.current = null;
    };
  }, [videoRef, facing, visible, attempt]);

  // Leaving the page drops an unfinished video; it must not upload behind the user's back.
  useEffect(() => () => recordingRef.current?.cancel(), []);

  const photo = useCallback(async () => {
    const video = videoRef.current;
    if (!video?.videoWidth) return;
    try {
      onCapture(await takePhoto(video));
    } catch {
      setProblem("unknown");
    }
  }, [videoRef, onCapture]);

  const record = useCallback(() => {
    if (!streamRef.current || recordingRef.current) return;
    try {
      recordingRef.current = startRecording(streamRef.current, (file) => {
        recordingRef.current = null;
        setRecording(false);
        const then = afterRecording.current;
        afterRecording.current = null;
        // Stay open to say so: the teacher would think the video was added.
        if (!file) return setProblem("recording");
        onCapture(file);
        then?.();
      });
      setRecording(true);
    } catch (error) {
      setProblem(error instanceof CameraError ? error.problem : "unknown");
    }
  }, [onCapture]);

  const stop = useCallback(() => recordingRef.current?.stop(), []);

  /** Run `then` once a running recording has been kept; straight away if there is none. */
  const finish = useCallback((then: () => void) => {
    if (!recordingRef.current) return then();
    afterRecording.current = then;
    recordingRef.current.stop();
  }, []);

  return {
    facing,
    ready,
    hasSound,
    recording,
    problem,
    onReady: () => setReady(true),
    switchCamera: () =>
      setFacing((f) => (f === "environment" ? "user" : "environment")),
    retry: () => {
      setProblem(null);
      setAttempt((n) => n + 1);
    },
    photo,
    record,
    stop,
    finish,
  };
}
