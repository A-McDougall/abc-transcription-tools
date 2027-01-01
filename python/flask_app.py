
# A very simple Flask Hello World app for you to get started with...

from flask import Flask, request, Response
from flask_cors import CORS, cross_origin
from music21 import converter
import subprocess, tempfile, os

app = Flask(__name__)

# Limits for this public, unauthenticated service. Conversion cost grows much
# faster than input size, so both the input and the run time are bounded.
MAX_ABC_BYTES = 256 * 1024
MAX_MIDI_BYTES = 40960  # Same limit that the ABC Transcription Tools apply
ABC2XML_TIMEOUT_SECONDS = 30

# Flask returns 413 for larger requests, allowing for multipart overhead
app.config['MAX_CONTENT_LENGTH'] = MAX_ABC_BYTES

# This was recommended in a forum post, made no difference
CORS(app, resources={r"/*": {"origins": "*"}})

@app.route("/abc2xml", methods=["POST"])
@cross_origin()
def abc2xml():
    try:
        theABC = request.get_data().decode("utf-8")
    except UnicodeDecodeError:
        return text_response("ABC must be UTF-8 text", 400)

    abcFile = write_to_temp_text_file(theABC)

    try:
        result = run_command(
            ["python", "mysite/abc2xml.py", abcFile]
        )
        return text_response(result, 200)
    except subprocess.TimeoutExpired:
        return text_response("ABC to MusicXML conversion timed out", 503)
    except ConversionError:
        return text_response("Error occurred during ABC to MusicXML", 400)
    finally:
        cleanup_temp_file(abcFile)

@app.route('/midi2xml', methods=['POST'])
@cross_origin()
def midi2xml():

    # Check if the request contains an ArrayBuffer named 'array_buffer' was 400
    if 'array_buffer' not in request.files:
        return 'No ArrayBuffer part', 400

    array_buffer = request.files['array_buffer']

    # Read binary data from the ArrayBuffer
    binary_data = array_buffer.read(MAX_MIDI_BYTES + 1)

    if len(binary_data) > MAX_MIDI_BYTES:
        return text_response("MIDI file is too large", 413)

    musicXMLFile = create_temp_file()

    try:
        # Convert MIDI to MusicXML
        musicxml_score = converter.parseData(binary_data, quarterLengthDivisors=(4,6))

        musicxml_score.write('musicxml', fp=musicXMLFile)

        with open(musicXMLFile+".musicxml", 'r') as file:
            file_content = file.read()
    except:
        cleanup_temp_file(musicXMLFile+".musicxml")
        cleanup_temp_file(musicXMLFile)
        return ("Error occured during MIDI to MusicXML",400);

    cleanup_temp_file(musicXMLFile+".musicxml")
    cleanup_temp_file(musicXMLFile)

    # Create a Flask response object with the file content
    response = Response(file_content, status=200, mimetype='text/plain')

    return response

class ConversionError(Exception):
    pass

def text_response(text, status):
    # Never serve converted user input as HTML
    response = Response(text, status=status, mimetype='text/plain')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response

def run_command(command):
    # Raises subprocess.TimeoutExpired if the conversion takes too long
    result = subprocess.run(command, shell=False, capture_output=True, text=True,
                            timeout=ABC2XML_TIMEOUT_SECONDS)

    if result.returncode != 0:
        # Log the details, but don't return server paths to the caller
        app.logger.error("abc2xml failed: %s", result.stderr)
        raise ConversionError()

    return result.stdout

def create_temp_file():
    # Create a temporary file in 'w+' mode (write mode)
    with tempfile.NamedTemporaryFile(mode='w+', delete=False) as temp_file:
        # Get the name of the temporary file
        temp_file_name = temp_file.name
    # Return the name of the temporary file
    return temp_file_name


def write_to_temp_text_file(text):
    # Create a temporary file in 'w+' mode (write mode)
    with tempfile.NamedTemporaryFile(mode='w+', delete=False) as temp_file:
        # Write text to the temporary file
        temp_file.write(text)
        # Get the name of the temporary file
        temp_file_name = temp_file.name
    # Return the name of the temporary file
    return temp_file_name

def cleanup_temp_file(temp_file_name):
    # Delete the temporary file
    try:
        os.remove(temp_file_name)
        print(f"Temporary file '{temp_file_name}' has been cleaned up.")
    except FileNotFoundError:
        print(f"Temporary file '{temp_file_name}' not found.")