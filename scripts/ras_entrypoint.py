import sys

from uvicorn import run

import robotics_application_services

# The services import their routers relative to their own folder
sys.path.insert(0, robotics_application_services.__path__[0])

from robotics_application_services.main import app

if __name__ == "__main__":
    run(app, host="0.0.0.0", port=8000, log_config=None)
