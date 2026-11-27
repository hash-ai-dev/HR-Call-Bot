import { useState, useEffect } from 'react';
import { X, Save } from 'lucide-react';
import { getSettings, updateSettings } from '../api';

interface SettingsModalProps {
    isOpen: boolean;
    onClose: () => void;
}

const SettingsModal = ({ isOpen, onClose }: SettingsModalProps) => {
    const [groqKey, setGroqKey] = useState('');
    const [twilioSid, setTwilioSid] = useState('');
    const [twilioToken, setTwilioToken] = useState('');
    const [twilioPhone, setTwilioPhone] = useState('');
    const [ngrokUrl, setNgrokUrl] = useState('');
    const [status, setStatus] = useState<string | null>(null);

    useEffect(() => {
        if (isOpen) {
            loadSettings();
        }
    }, [isOpen]);

    const loadSettings = async () => {
        try {
            const data = await getSettings();
            setGroqKey(data.GROQ_API_KEY || '');
            setTwilioSid(data.TWILIO_ACCOUNT_SID || '');
            setTwilioToken(data.TWILIO_AUTH_TOKEN || '');
            setTwilioPhone(data.TWILIO_PHONE_NUMBER || '');
            setNgrokUrl(data.BASE_URL || '');
        } catch (error) {
            console.error("Failed to load settings", error);
        }
    };

    const handleSave = async () => {
        try {
            await updateSettings(groqKey, twilioSid, twilioToken, twilioPhone, ngrokUrl);
            setStatus('Settings saved successfully!');
            setTimeout(() => setStatus(null), 3000);
        } catch (error) {
            console.error("Failed to save settings", error);
            setStatus('Failed to save settings.');
        }
    };

    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center z-50">
            <div className="bg-gray-900 border border-gray-700 p-6 rounded-xl w-full max-w-md shadow-2xl">
                <div className="flex justify-between items-center mb-6">
                    <h2 className="text-xl font-semibold text-white">Settings</h2>
                    <button onClick={onClose} className="text-gray-400 hover:text-white">
                        <X size={24} />
                    </button>
                </div>

                <div className="space-y-4">
                    <div>
                        <label className="block text-sm font-medium text-gray-400 mb-1">Groq API Key</label>
                        <input
                            type="password"
                            value={groqKey}
                            onChange={(e) => setGroqKey(e.target.value)}
                            className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                            placeholder="gsk_..."
                        />
                        <p className="text-xs text-gray-500 mt-1">Required for high-quality voice recognition.</p>
                    </div>

                    <div className="border-t border-gray-800 pt-4">
                        <h3 className="text-sm font-bold text-gray-300 mb-3 uppercase tracking-wider">Twilio Configuration</h3>

                        <div className="space-y-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-400 mb-1">Account SID</label>
                                <input
                                    type="text"
                                    value={twilioSid}
                                    onChange={(e) => setTwilioSid(e.target.value)}
                                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                                    placeholder="AC..."
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-400 mb-1">Auth Token</label>
                                <input
                                    type="password"
                                    value={twilioToken}
                                    onChange={(e) => setTwilioToken(e.target.value)}
                                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                                    placeholder="Auth Token"
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-400 mb-1">Twilio Phone Number</label>
                                <input
                                    type="text"
                                    value={twilioPhone}
                                    onChange={(e) => setTwilioPhone(e.target.value)}
                                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                                    placeholder="+1..."
                                />
                            </div>

                            <div>
                                <label className="block text-sm font-medium text-gray-400 mb-1">Public Base URL (Ngrok)</label>
                                <input
                                    type="text"
                                    value={ngrokUrl}
                                    onChange={(e) => setNgrokUrl(e.target.value)}
                                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-white focus:ring-2 focus:ring-blue-500 outline-none"
                                    placeholder="https://your-ngrok.app"
                                />
                                <p className="text-xs text-gray-500 mt-1">Required for Twilio Webhooks to reach your local server.</p>
                            </div>
                        </div>
                    </div>

                    {status && (
                        <div className={`text-sm ${status.includes('Failed') ? 'text-red-400' : 'text-green-400'}`}>
                            {status}
                        </div>
                    )}

                    <button
                        onClick={handleSave}
                        className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded-lg transition-colors flex items-center justify-center space-x-2"
                    >
                        <Save size={18} />
                        <span>Save Settings</span>
                    </button>
                </div>
            </div>
        </div>
    );
};

export default SettingsModal;
