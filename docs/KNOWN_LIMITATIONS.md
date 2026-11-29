# Known limitations

- Safety review supports locally provisioned individual reviewer credentials. Anyone with database or container access can alter records; reviewer qualifications and access controls are the operator's responsibility. Nginx rate limiting does not protect direct backend access; the API needs HTTPS outside localhost. In-flight requests authenticated before revocation may finish. Do not expose this prototype to untrusted networks or store sensitive data without additional security controls.
- Direct message corrections retain a revision history and withdraw prior approved versions pending fresh approval and safety review. Consent withdrawal is not implemented.
- A configured Gemini key is not validated at startup. With separate explicit consent, it can choose between predefined follow-ups for the same interview field and select from up to 50 approved same-language records. It does not translate. Valid-key provider behavior has not been verified.
- Core interface labels and consent text have Hindi and Tamil translations; some interface text and browser voice errors remain English. Some requested voice commands and automatic translation remain incomplete.
- Browser recognition varies by browser and can require a network service. Real microphone and permission behavior have not been validated. Opt-in local recovery stores unsent text only; a page reload does not resume a session token.
- Existing sessions created before session tokens were introduced cannot be resumed. Existing records remain in the database.
- Docker and container volume persistence have not been verified in the current environment. See the test report for executed checks.
