"""Spool data of the PixxelSpool scale (scale_ui.h). A component only so that its header is part of esphome.h and
comes before the generated globals, which are of its types; "includes:" would land after them."""
import esphome.config_validation as cv

AUTO_LOAD = ["json"]
CODEOWNERS = []

CONFIG_SCHEMA = cv.Schema({})


async def to_code(config):
    pass
