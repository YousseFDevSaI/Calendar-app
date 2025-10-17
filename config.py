# config.py

class Config:
    SECRET_KEY = 'your_secret_key'
   
    # Database configuration
    DB_CONFIG = {
        'server': '172.16.16.13',
        'database': 'PCDB_PROD',
        'username': 'sa',
        'password': 'Pyramids@2022'
    }
    FACILITY_DB_CONFIG = {
        'server': '172.16.16.13',
        'database': 'FACILITY',
        'username': 'sa',
        'password': 'Pyramids@2022'
    }

    # OAuth configuration within the class
    OAUTH_PROVIDERS = {
        'sso_provider': {
            'client_id': '......',
            'client_secret': '......',
            'authorize_url': 'https://login.microsoftonline.com/159d77ac-d095-413e-a321-88480be90067/oauth2/v2.0/authorize',
            'access_token_url': 'https://login.microsoftonline.com/159d77ac-d095-413e-a321-88480be90067/oauth2/v2.0/token',
            'redirect_uri': 'https://admintimetable.eslsca.edu.eg/callback',
            # Additional provider-specific configuration if needed
        }
    }