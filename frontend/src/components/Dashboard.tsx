import { useState } from 'react';
import { Upload, FileText, CheckCircle, Smartphone, Phone } from 'lucide-react';
import { uploadJD, uploadResume, matchCandidates, startTwilioCall } from '../api';
import BrowserCall from './BrowserCall';
import SettingsModal from './SettingsModal';
import { Settings as SettingsIcon } from 'lucide-react';

const Dashboard = () => {
    const [jdFile, setJdFile] = useState<File | null>(null);
    const [resumeFile, setResumeFile] = useState<File | null>(null);
    const [matchResult, setMatchResult] = useState<any>(null);
    const [loading, setLoading] = useState(false);
    const [inCall, setInCall] = useState(false);
    const [parsedData, setParsedData] = useState<{ jd?: any, resume?: any }>({});
    const [useAiParsing, setUseAiParsing] = useState(false);
    const [phoneNumber, setPhoneNumber] = useState('');
    const [calling, setCalling] = useState(false);
    const [showSettings, setShowSettings] = useState(false);

    const handleMatch = async () => {
        if (!jdFile || !resumeFile) return;
        setLoading(true);
        try {
            // 1. Upload & Parse JD
            const jdData = await uploadJD(jdFile);
            setParsedData(prev => ({ ...prev, jd: jdData }));

            // 2. Upload & Parse Resume
            const resumeData = await uploadResume(resumeFile, useAiParsing);
            setParsedData(prev => ({ ...prev, resume: resumeData }));

            // 3. Match - Use already parsed objects for consistency
            const result = await matchCandidates(jdData, resumeData);
            setMatchResult(result);
        } catch (error) {
            console.error(error);
            alert("Error analyzing files.");
        } finally {
            setLoading(false);
        }
    };

    if (inCall) {
        return (
            <div className="h-screen w-full bg-slate-950 flex flex-col items-center justify-center">
                <div className="w-full max-w-4xl h-[80vh]">
                    <BrowserCall
                        candidateName={parsedData.resume?.candidate_name || "Candidate"}
                        role={parsedData.jd?.role || "Applicant"}
                        resumeData={parsedData.resume ? JSON.stringify(parsedData.resume) : undefined}
                        onEndCall={() => setInCall(false)}
                    />
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-slate-50 text-slate-900 font-sans">
            <header className="bg-white border-b border-slate-200 py-4 px-8 flex justify-between items-center sticky top-0 z-10">
                <h1 className="text-xl font-bold bg-gradient-to-r from-blue-600 to-indigo-600 bg-clip-text text-transparent">
                    AI Recruiter
                </h1>
                <div className="flex items-center space-x-4 text-sm text-slate-500">
                    <button
                        onClick={() => setShowSettings(true)}
                        className="p-2 hover:bg-slate-100 rounded-full transition-colors text-slate-600"
                        title="Settings"
                    >
                        <SettingsIcon size={20} />
                    </button>
                    <span>v1.0.0</span>
                </div>
            </header>

            <SettingsModal isOpen={showSettings} onClose={() => setShowSettings(false)} />

            <main className="max-w-7xl mx-auto p-8 grid grid-cols-1 lg:grid-cols-2 gap-12">

                {/* Left Column: Uploads */}
                <div className="space-y-8">
                    <section className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                        <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                            <FileText className="text-blue-500" /> Job Description
                        </h2>
                        <div className="border-2 border-dashed border-slate-200 rounded-xl p-8 text-center hover:bg-slate-50 transition-colors cursor-pointer relative">
                            <input
                                type="file"
                                className="absolute inset-0 opacity-0 cursor-pointer"
                                onChange={(e) => setJdFile(e.target.files?.[0] || null)}
                                accept=".pdf,.docx,.txt"
                            />
                            {jdFile ? (
                                <div className="text-green-600 flex flex-col items-center">
                                    <CheckCircle size={32} />
                                    <span className="mt-2 font-medium">{jdFile.name}</span>
                                </div>
                            ) : (
                                <div className="text-slate-400 flex flex-col items-center">
                                    <Upload size={32} />
                                    <span className="mt-2 text-sm">Drop JD file here or click to upload</span>
                                </div>
                            )}
                        </div>
                    </section>

                    <section className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
                        <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                            <FileText className="text-purple-500" /> Candidate Resume
                        </h2>
                        <div className="border-2 border-dashed border-slate-200 rounded-xl p-8 text-center hover:bg-slate-50 transition-colors cursor-pointer relative">
                            <input
                                type="file"
                                className="absolute inset-0 opacity-0 cursor-pointer"
                                onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                                accept=".pdf,.docx,.txt"
                            />
                            {resumeFile ? (
                                <div className="text-green-600 flex flex-col items-center">
                                    <CheckCircle size={32} />
                                    <span className="mt-2 font-medium">{resumeFile.name}</span>
                                </div>
                            ) : (
                                <div className="text-slate-400 flex flex-col items-center">
                                    <Upload size={32} />
                                    <span className="mt-2 text-sm">Drop Resume file here or click to upload</span>
                                </div>
                            )}
                        </div>
                    </section>

                    <section className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100 flex items-center justify-between">
                        <div>
                            <h2 className="text-md font-semibold text-slate-800">Deep AI Resume Extraction</h2>
                            <p className="text-sm text-slate-500 mt-1">Uses Ollama to extract candidate data (Slower but generates name & skills).</p>
                        </div>
                        <label className="relative inline-flex items-center cursor-pointer">
                            <input
                                type="checkbox"
                                className="sr-only peer"
                                checked={useAiParsing}
                                onChange={(e) => setUseAiParsing(e.target.checked)}
                            />
                            <div className="w-11 h-6 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
                        </label>
                    </section>

                    <button
                        onClick={handleMatch}
                        disabled={!jdFile || !resumeFile || loading}
                        className={`w-full py-4 rounded-xl font-bold text-white shadow-lg transition-all transform hover:scale-[1.02] active:scale-[0.98] ${!jdFile || !resumeFile ? 'bg-slate-300 cursor-not-allowed' :
                            loading ? 'bg-blue-400 cursor-wait' : 'bg-gradient-to-r from-blue-600 to-indigo-600'
                            }`}
                    >
                        {loading ? 'Analyzing...' : 'Analyze & Match'}
                    </button>
                </div>

                {/* Right Column: Results */}
                <div className="space-y-8">
                    {matchResult ? (
                        <div className="bg-white p-8 rounded-2xl shadow-xl border border-slate-100 animate-in fade-in slide-in-from-bottom-4 duration-500">
                            <div className="flex justify-between items-start mb-6">
                                <div>
                                    <h3 className="text-2xl font-bold text-slate-800">Match Score</h3>
                                    <p className="text-slate-500">AI Compatibility Analysis</p>
                                </div>
                                <div className={`text-4xl font-black ${matchResult.match_percentage > 70 ? 'text-green-500' : matchResult.match_percentage > 40 ? 'text-yellow-500' : 'text-red-500'}`}>
                                    {matchResult.match_percentage}%
                                </div>
                            </div>

                            <div className="space-y-4 mb-8">
                                {Object.entries(matchResult.breakdown).map(([key, score]: any) => (
                                    <div key={key}>
                                        <div className="flex justify-between text-sm font-medium mb-1 capitalize text-slate-600">
                                            <span>{key} Match</span>
                                            <span>{score} pts</span>
                                        </div>
                                        <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                                            <div
                                                className="h-full bg-blue-500 rounded-full transition-all duration-1000"
                                                style={{ width: `${(score / (key === 'skills' ? 40 : key === 'experience' ? 25 : key === 'domain' ? 15 : 10)) * 100}%` }}
                                            />
                                        </div>
                                    </div>
                                ))}
                            </div>

                            <div className="space-y-3">
                                <button
                                    onClick={() => setInCall(true)}
                                    className="w-full py-4 bg-slate-900 text-white rounded-xl font-bold flex items-center justify-center gap-2 hover:bg-slate-800 transition-colors"
                                >
                                    <Smartphone size={20} />
                                    <span>Simulate Web Call</span>
                                </button>

                                <div className="flex gap-2">
                                    <input
                                        type="tel"
                                        placeholder="+919876543210 (E.164 format)"
                                        className="flex-1 px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                                        value={phoneNumber}
                                        onChange={(e) => setPhoneNumber(e.target.value)}
                                    />
                                    <button
                                        onClick={async () => {
                                            if (!phoneNumber) return alert("Enter phone number");
                                            setCalling(true);
                                            try {
                                                const sessionId = `sess_${Math.random().toString(36).substr(2, 9)}`;
                                                await startTwilioCall(phoneNumber, sessionId, parsedData.resume?.candidate_name || "Candidate", parsedData.jd?.role || "Applicant");
                                                alert("Call Initiated via Twilio!");
                                            } catch (e) {
                                                console.error(e);
                                                alert("Failed to start Twilio call");
                                            } finally {
                                                setCalling(false);
                                            }
                                        }}
                                        disabled={calling}
                                        className="bg-green-600 text-white px-6 rounded-xl font-bold flex items-center justify-center gap-2 hover:bg-green-700 transition-colors disabled:opacity-50"
                                    >
                                        <Phone size={20} />
                                        <span>{calling ? 'Dialing...' : 'Call Mobile'}</span>
                                    </button>
                                </div>
                                <p className="text-xs text-center text-slate-400">
                                    *Requires Twilio Env Vars & ngrok
                                </p>
                            </div>
                        </div>
                    ) : (
                        <div className="h-full flex flex-col items-center justify-center text-slate-400 border-2 border-dashed border-slate-200 rounded-2xl p-12 bg-slate-50/50">
                            <div className="w-16 h-16 bg-white rounded-full flex items-center justify-center shadow-sm mb-4">
                                <CheckCircle className="text-slate-200" size={32} />
                            </div>
                            <p>Upload files to see analysis</p>
                        </div>
                    )}
                </div>
            </main >

        </div >
    );
};

export default Dashboard;
