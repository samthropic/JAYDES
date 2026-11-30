"""Local MongoDB server for regions, health checks, and Swagger docs."""
import os

from flask import Flask
from flask_cors import CORS
from flask_restx import Api


def create_app():
    """Create a Regions-only server for a fresh local development process."""
    os.environ['CLOUD_MONGO'] = '0'

    from server import endpoints as ep

    app = Flask(__name__)
    CORS(app)
    api = Api(app, title='Local Regions API', version='1.0')
    for model in (
            ep.region_model, ep.regions_model, ep.region_response_model,
            ep.region_input_model, ep.region_update_model,
            ep.region_states_model, ep.state_model, ep.health_model):
        api.models[model.name] = model

    api.add_resource(ep.Regions, '/regions')
    api.add_resource(ep.Region, '/regions/<region_id>')
    api.add_resource(ep.RegionStates, '/regions/<region_id>/states')
    api.add_resource(ep.Health, '/health')
    return app
