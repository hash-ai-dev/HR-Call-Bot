from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather
from app.core.config import settings
from app.services.interview_service import interview_manager
import asyncio
import re
import urllib.parse

from app.services.settings_service import settings_service

class TwilioService:
    def __init__(self):
        self.client = None
        self.reinit()

    def reinit(self):
        """
        Re-initializes the Twilio client using settings from the JSON store or environment.
        """
        account_sid = settings_service.get_setting("TWILIO_ACCOUNT_SID", settings.TWILIO_ACCOUNT_SID)
        auth_token = settings_service.get_setting("TWILIO_AUTH_TOKEN", settings.TWILIO_AUTH_TOKEN)
        
        if account_sid and auth_token:
            try:
                self.client = Client(account_sid, auth_token)
                print(f"[Twilio] Client (re)initialized successfully.")
            except Exception as e:
                print(f"[Twilio] Client Init Error: {e}")
        else:
            self.client = None
            print(f"[Twilio] Client not initialized: Credentials missing.")

    async def make_call(self, to_number: str, session_id: str, candidate_name: str, role: str):
        """
        Initiates an outbound call to the candidate.
        Ensures the to_number is in E.164 format.
        """
        if not self.client:
            return {"error": "Twilio credentials not configured"}

        # Sanitize and format to E.164
        # Remove all non-numeric characters except +
        sanitized_number = re.sub(r'[^\d+]', '', to_number)
        
        # If no + is present, assume it might be missing and add it if it looks like a full number
        # Note: This is a best-effort. Ideally the user provides the + and country code.
        if not sanitized_number.startswith('+'):
            # If it's 10 digits, it might be a local US/India number without country code
            # But we don't know the country, so we should really just warn or require it.
            # However, for convenience, we can check if it already has a likely country code.
            # For now, let's just prepend + if it's missing, but it's tricky without knowing the country.
            # If it has more than 10 digits, it likely has a country code.
            # Let's just enforce that it MUST eventually have a + for Twilio.
            sanitized_number = '+' + sanitized_number
            print(f"[Twilio] Prepended + to number: {sanitized_number}")

        # Initialize interview state
        greeting = await interview_manager.start_interview(session_id, candidate_name, role)
        
        # Webhook URL that Twilio will hit when call connects
        # We pass the greeting as a query param so the first TwiML response knows what to say
        encoded_greeting = urllib.parse.quote(greeting)
        base_url = settings_service.get_setting("BASE_URL", settings.BASE_URL)
        webhook_url = f"{base_url}/api/v1/twilio/connect?session_id={session_id}&greeting={encoded_greeting}"

        from_number = settings_service.get_setting("TWILIO_PHONE_NUMBER", settings.TWILIO_PHONE_NUMBER)

        try:
            call = self.client.calls.create(
                to=sanitized_number,
                from_=from_number,
                url=webhook_url
            )
            return {"call_sid": call.sid, "status": "initiated"}
        except Exception as e:
            print(f"Twilio Call Error: {e}")
            return {"error": str(e)}

    def generate_twiml_response(self, text: str, session_id: str, end_call: bool = False):
        """
        Generates TwiML to Say text and Gather speech.
        """
        response = VoiceResponse()
        
        # 1. AI SPEAKS
        # We can use Twilio's TTS or stream audio from our Edge TTS. 
        # For simplicity, we use Twilio's high quality neural voice here.
        response.say(text, voice='Polly.Matthew-Neural')

        if end_call:
            response.hangup()
            return response.to_xml()

        # 2. USER SPEAKS (Gather)
        # We wait for user speech input
        base_url = settings_service.get_setting("BASE_URL", settings.BASE_URL)
        gather = Gather(
            input='speech',
            action=f"{base_url}/api/v1/twilio/gather?session_id={session_id}",
            method='POST',
            speechTimeout='auto'
        )
        response.append(gather)

        # If no input, redirect to gather again (loop)
        response.redirect(f"{base_url}/api/v1/twilio/gather?session_id={session_id}")

        return response.to_xml()

twilio_service = TwilioService()
