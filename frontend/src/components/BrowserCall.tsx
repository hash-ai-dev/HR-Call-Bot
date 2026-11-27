import { useState, useEffect, useRef } from 'react';
import { Mic, Phone, PhoneOff, Volume2 } from 'lucide-react';
import { startInterview } from '../api';

interface BrowserCallProps {
    candidateName: string;
    role: string;
    resumeData?: string;
    onEndCall: () => void;
}

const VAD_THRESHOLD = 25; // Raised from 15 to ignore louder background noises/breathing
const SILENCE_TIMEOUT = 2800; // Increased to 2.8 seconds to allow candidate to pause and think
const SPEECH_FRAMES_REQUIRED = 15; // Raised from 5: Require ~240ms of sustained sound to trigger

const BrowserCall = ({ candidateName, role, resumeData, onEndCall }: BrowserCallProps) => {
    const [status, setStatus] = useState<'idle' | 'connecting' | 'connected' | 'speaking' | 'listening' | 'processing'>('idle');
    const [transcript, setTranscript] = useState<string[]>([]);
    // Removed unused errorMsg
    const [sessionId] = useState(`sess_${Math.random().toString(36).substr(2, 9)}`);
    const [audioLevel, setAudioLevel] = useState(0);

    // Audio & VAD Refs
    const mediaRecorderRef = useRef<MediaRecorder | null>(null);
    const audioChunksRef = useRef<Blob[]>([]);
    const audioContextRef = useRef<AudioContext | null>(null);
    const analyserRef = useRef<AnalyserNode | null>(null);
    const animationFrameRef = useRef<number | null>(null);

    const wsRef = useRef<WebSocket | null>(null);
    const isRecordingRef = useRef(false);
    const lastSpeechTimeRef = useRef<number>(0);
    const speechFramesCountRef = useRef<number>(0);

    // Audio Playback Queue
    const audioQueueRef = useRef<Float32Array[]>([]);
    const isPlayingAudioRef = useRef(false);
    const currentAudioSourceRef = useRef<AudioBufferSourceNode | null>(null);

    // Stop current AI playback
    const stopAudioPlayback = () => {
        if (currentAudioSourceRef.current) {
            currentAudioSourceRef.current.stop();
            currentAudioSourceRef.current.disconnect();
            currentAudioSourceRef.current = null;
        }
        audioQueueRef.current = [];
        isPlayingAudioRef.current = false;
        setStatus('connected');
    };

    // Play next chunk in queue sequentially
    const playNextAudio = () => {
        if (isPlayingAudioRef.current || audioQueueRef.current.length === 0) {
            if (audioQueueRef.current.length === 0 && isPlayingAudioRef.current === false) {
                setStatus(prev => prev === 'speaking' ? 'connected' : prev);
            }
            return;
        }

        isPlayingAudioRef.current = true;
        setStatus('speaking');

        const audioCtx = audioContextRef.current;
        if (!audioCtx) return;

        const floatArray = audioQueueRef.current.shift()!;
        const buffer = audioCtx.createBuffer(1, floatArray.length, 24000);
        buffer.copyToChannel(floatArray as Float32Array<ArrayBuffer>, 0);

        const source = audioCtx.createBufferSource();
        source.buffer = buffer;
        source.connect(audioCtx.destination);

        currentAudioSourceRef.current = source;

        source.onended = () => {
            currentAudioSourceRef.current = null;
            isPlayingAudioRef.current = false;
            playNextAudio();
        };

        source.start();
    };

    useEffect(() => {
        // Setup Web Audio API and VAD with strict AEC
        navigator.mediaDevices.getUserMedia({
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true
            }
        })
            .then(stream => {
                const mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
                mediaRecorderRef.current = mediaRecorder;

                mediaRecorder.ondataavailable = (event) => {
                    if (event.data.size > 0) {
                        audioChunksRef.current.push(event.data);
                    }
                };

                mediaRecorder.onstop = () => {
                    const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
                    audioChunksRef.current = [];
                    isRecordingRef.current = false;

                    if (audioBlob.size > 1000 && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                        setStatus('processing');
                        // Read blob as base64
                        const reader = new FileReader();
                        reader.readAsDataURL(audioBlob);
                        reader.onloadend = () => {
                            const base64data = (reader.result as string).split(',')[1];
                            wsRef.current?.send(JSON.stringify({
                                type: 'audio_input',
                                audio: base64data
                            }));
                        };
                    } else {
                        setStatus('connected');
                    }
                };

                const audioContext = new (window.AudioContext || (window as any).webkitAudioContext)();
                audioContextRef.current = audioContext;
                const analyser = audioContext.createAnalyser();
                analyser.fftSize = 256;
                analyserRef.current = analyser;
                const source = audioContext.createMediaStreamSource(stream);
                source.connect(analyser);

                const updateVisualizer = () => {
                    // Always show visualizer
                    const dataArray = new Uint8Array(analyser.frequencyBinCount);
                    analyser.getByteFrequencyData(dataArray);

                    let sum = 0;
                    for (let i = 0; i < dataArray.length; i++) {
                        sum += dataArray[i];
                    }
                    const average = sum / dataArray.length;
                    setAudioLevel(average);

                    // Hands-Free VAD Logic + Barge-in Interruption
                    setStatus(currentStatus => {
                        const now = Date.now();

                        // We always listen, even if 'speaking'
                        if (currentStatus === 'connected' || currentStatus === 'listening' || currentStatus === 'speaking') {

                            if (average > VAD_THRESHOLD) {
                                speechFramesCountRef.current += 1;
                                lastSpeechTimeRef.current = now;

                                // Only trigger if sound is sustained (not a sudden door slam/click)
                                if (speechFramesCountRef.current >= SPEECH_FRAMES_REQUIRED) {
                                    // BARGE-IN: If the AI is currently talking, interrupt it!
                                    if (currentStatus === 'speaking') {
                                        console.log("[VAD] Sustained Interrupt detected! Halting AI.");
                                        stopAudioPlayback();

                                        // Notify backend to cancel the current generation task
                                        if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                                            wsRef.current.send(JSON.stringify({ type: 'interrupt' }));
                                        }
                                    }

                                    if (!isRecordingRef.current) {
                                        startRecording();
                                    }
                                }
                            } else {
                                // Volume dropped below threshold, reset the sustained counter
                                speechFramesCountRef.current = 0;

                                if (isRecordingRef.current && now - lastSpeechTimeRef.current > SILENCE_TIMEOUT) {
                                    stopRecording();
                                }
                            }
                        }
                        return currentStatus;
                    });

                    animationFrameRef.current = requestAnimationFrame(updateVisualizer);
                };
                updateVisualizer();
            })
            .catch(err => {
                console.error("Microphone access denied:", err);
            });

        return () => {
            if (animationFrameRef.current) cancelAnimationFrame(animationFrameRef.current);
            if (audioContextRef.current) audioContextRef.current.close();
            if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
                mediaRecorderRef.current.stop();
            }
            if (wsRef.current) wsRef.current.close();
        };
    }, []); // eslint-disable-line react-hooks/exhaustive-deps


    const connectWebSocket = () => {
        const ws = new WebSocket(`ws://localhost:8000/api/v1/interview/ws/${sessionId}`);

        ws.onopen = () => {
            console.log("[WS] Connected");
        };

        ws.onmessage = (event) => {
            const data = JSON.parse(event.data);

            if (data.type === 'transcript') {
                setTranscript(prev => [...prev, `You: ${data.text}`]);
            } else if (data.type === 'ai_transcript_chunk') {
                setTranscript(prev => {
                    const newTranscript = [...prev];
                    const lastIndex = newTranscript.length - 1;
                    if (lastIndex >= 0 && newTranscript[lastIndex].startsWith('AI: ')) {
                        newTranscript[lastIndex] += data.text;
                    } else {
                        newTranscript.push(`AI: ${data.text}`);
                    }

                    // The LLM streams in chunks. An '[END_CALL]' tag might be split across two messages
                    // e.g., '...[END' and '_CALL]...'. By checking the assembled string here, we catch it reliably!
                    if (newTranscript[lastIndex].includes('[END_CALL]')) {
                        console.log("[WS] Call ended by AI limit/command.");
                        newTranscript[lastIndex] = newTranscript[lastIndex].replace(/\[END_CALL\]/g, '');
                        // Delay the teardown slightly so state updates
                        setTimeout(() => onEndCall(), 500);
                    }

                    return newTranscript;
                });
            } else if (data.type === 'audio_chunk') {
                // Decode Float32 PCM bytes
                const binary = atob(data.audio);
                const bytes = new Uint8Array(binary.length);
                for (let i = 0; i < binary.length; i++) {
                    bytes[i] = binary.charCodeAt(i);
                }
                const floatArray = new Float32Array(bytes.buffer);

                audioQueueRef.current.push(floatArray);
                playNextAudio();
            } else if (data.type === 'message_complete') {
                // The complete message generation finished via backend
            }
        };

        ws.onclose = () => {
            console.log("[WS] Disconnected");
        };

        wsRef.current = ws;
    };


    const startCall = async () => {
        setStatus('connecting');

        if (audioContextRef.current && audioContextRef.current.state === 'suspended') {
            await audioContextRef.current.resume();
        }

        connectWebSocket();

        try {
            const data = await startInterview(sessionId, candidateName, role, resumeData || "");
            setStatus('speaking');
            setTranscript(prev => [...prev, `AI: ${data.text}`]);

            // Backend sends the initial greeting via normal audio URL, we can use an audio element for the first msg
            if (data.audio_url) {
                const audio = new Audio(`http://localhost:8000${data.audio_url}`);
                audio.onended = () => {
                    setStatus('connected');
                    lastSpeechTimeRef.current = Date.now(); // reset VAD timer
                };
                audio.play();
            } else {
                setStatus('connected');
            }
        } catch (err) {
            console.error("Failed to start call:", err);
            setStatus('idle');
        }
    };

    const startRecording = () => {
        stopAudioPlayback();
        if (mediaRecorderRef.current && mediaRecorderRef.current.state === "inactive") {
            audioChunksRef.current = [];
            isRecordingRef.current = true;
            mediaRecorderRef.current.start();
            setStatus('listening');
        }
    };

    const stopRecording = () => {
        if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
            mediaRecorderRef.current.stop();
        }
    };

    const endCall = () => {
        stopAudioPlayback();
        if (wsRef.current) wsRef.current.close();
        if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
            mediaRecorderRef.current.stop();
        }
        setStatus('idle');
        onEndCall();
    };

    return (
        <div className="flex flex-col items-center justify-center h-full p-8 bg-black text-white rounded-xl shadow-2xl relative overflow-hidden">
            <div className={`absolute inset-0 opacity-20 transition-opacity duration-500 ${status === 'speaking' ? 'bg-blue-900 animate-pulse' : 'bg-gray-900'}`}></div>

            <div className="z-10 flex flex-col items-center space-y-8 w-full max-w-2xl">
                <div className="text-2xl font-light tracking-wide text-blue-200">
                    {status === 'idle' ? 'Ready to Call' :
                        status === 'connecting' ? 'Calling...' :
                            status === 'speaking' ? 'AI Speaking...' :
                                status === 'listening' ? 'Recording...' :
                                    status === 'processing' ? 'Thinking...' : 'Connected (Hands-Free Active)'}
                </div>

                <div className="h-64 w-full overflow-y-auto bg-gray-800/50 p-4 rounded-lg text-sm space-y-2 border border-gray-700 scrollbar-thin scrollbar-thumb-gray-600 flex flex-col">
                    {transcript.map((line, i) => (
                        <div key={i} className={`p-2 rounded-md w-fit max-w-[80%] ${line.startsWith('You:') ? 'text-gray-200 bg-gray-700/50 self-end ml-auto text-right' : 'text-blue-100 bg-blue-900/40 self-start mr-auto text-left'}`}>
                            {line}
                        </div>
                    ))}
                    {transcript.length === 0 && <span className="text-gray-500 mx-auto">Transcript will appear here...</span>}
                </div>

                <div className="flex flex-col items-center space-y-6 w-full">
                    {/* Controls */}
                    <div className="flex items-center space-x-6">
                        {status === 'idle' ? (
                            <button
                                onClick={startCall}
                                className="bg-green-600 hover:bg-green-700 text-white px-8 py-4 rounded-full font-bold text-lg shadow-lg flex items-center gap-2 transition-all hover:scale-105"
                            >
                                <Phone size={24} />
                                <span>Start Interview</span>
                            </button>
                        ) : (
                            <>
                                {status === 'connected' && (
                                    <div className="px-8 py-4 rounded-full font-medium text-lg text-green-400 border border-green-700 bg-green-900/30 flex items-center gap-2">
                                        <Mic size={24} className="animate-pulse" />
                                        <span>Listening automatically...</span>
                                    </div>
                                )}

                                {status === 'listening' && (
                                    <div className="px-8 py-4 rounded-full font-medium text-lg text-red-400 border border-red-700 bg-red-900/30 flex items-center gap-2">
                                        <Mic size={24} className="animate-pulse" />
                                        <span>Capturing your voice...</span>
                                    </div>
                                )}

                                {(status === 'speaking' || status === 'processing') && (
                                    <div className="px-8 py-4 rounded-full font-medium text-lg text-blue-400 border border-blue-700 bg-blue-900/30 flex items-center gap-2">
                                        {status === 'processing' ? (
                                            <>
                                                <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce"></div>
                                                <span>Thinking...</span>
                                            </>
                                        ) : (
                                            <>
                                                <Volume2 size={24} className="animate-pulse" />
                                                <span>Speaking...</span>
                                            </>
                                        )}
                                    </div>
                                )}

                                <button
                                    onClick={endCall}
                                    className="bg-gray-700 hover:bg-red-600 text-white p-4 rounded-full shadow-lg transition-all hover:scale-105"
                                    title="End Call"
                                >
                                    <PhoneOff size={24} />
                                </button>
                            </>
                        )}
                    </div>

                    <div className="w-full max-w-xs h-2 bg-gray-800 rounded-full overflow-hidden mt-4 relative">
                        <div
                            className={`h-full transition-all duration-75 ${status === 'listening' ? 'bg-red-500' : 'bg-green-500'}`}
                            style={{ width: `${Math.min(audioLevel * 2, 100)}%` }}
                        ></div>
                        {/* Threshold Marker */}
                        <div className="absolute top-0 bottom-0 w-0.5 bg-yellow-500/50" style={{ left: `${Math.min(VAD_THRESHOLD * 2, 100)}%` }}></div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default BrowserCall;
