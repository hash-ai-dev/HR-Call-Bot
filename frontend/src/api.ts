import axios from 'axios';

const API_BASE = 'http://localhost:8000/api/v1';

export const api = axios.create({
    baseURL: API_BASE,
    headers: {
        'Content-Type': 'application/json',
    },
});

export const uploadJD = async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const response = await api.post('/extract-jd', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
};

export const uploadResume = async (file: File, useAi: boolean = false) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('use_ai', useAi ? 'true' : 'false');
    const response = await api.post('/extract-resume', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
};

export const matchCandidates = async (jd: any, resume: any) => {
    const response = await api.post('/match', { jd, resume });
    return response.data;
};

export const startInterview = async (sessionId: string, candidateName: string, role: string, resumeText: string = "") => {
    const response = await api.post('/interview/start', null, {
        params: { session_id: sessionId, candidate_name: candidateName, role: role, resume_text: resumeText }
    });
    return response.data;
};

export const sendChat = async (sessionId: string, userText: string) => {
    const response = await api.post('/interview/chat', null, {
        params: { session_id: sessionId, user_text: userText }
    });
    return response.data;
};

export const startTwilioCall = async (toNumber: string, sessionId: string, candidateName: string, role: string) => {
    const response = await api.post('/twilio/call', null, {
        params: { to_number: toNumber, session_id: sessionId, candidate_name: candidateName, role: role }
    });
    return response.data;
};

export const sendAudioChat = async (sessionId: string, audioBlob: Blob) => {
    const formData = new FormData();
    formData.append('session_id', sessionId);
    formData.append('file', audioBlob, 'recording.webm');

    const response = await api.post('/interview/audio-chat', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
};

export const getSettings = async () => {
    const response = await api.get('/settings');
    return response.data;
};

export const updateSettings = async (groqApiKey: string, twilioSid: string = "", twilioToken: string = "", twilioPhone: string = "", ngrokUrl: string = "") => {
    const response = await api.post('/settings', {
        groq_api_key: groqApiKey,
        twilio_account_sid: twilioSid,
        twilio_auth_token: twilioToken,
        twilio_phone_number: twilioPhone,
        ngrok_url: ngrokUrl
    });
    return response.data;
};
