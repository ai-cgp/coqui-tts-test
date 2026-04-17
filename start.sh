
echo "Starting XTTS v2 Server..."

# Kill process on port 5002 if exists
PORT=5002
echo "Cleaning up port $PORT..."
lsof -ti:$PORT | xargs kill -9 2>/dev/null || true

echo "Model: tts_models/multilingual/multi-dataset/xtts_v2"
echo "Model: tts_models/multilingual/multi-dataset/xtts_v2"
echo "Voices Path: ./voices"

# Function to wait for server and open browser
(
    echo "Waiting for server to start..."
    while ! curl -s http://localhost:5002 > /dev/null; do
        sleep 2
    done
    echo "Server started! Opening browser..."
    open http://localhost:5002
) &

python3 -m TTS.server.server \
    --model_path ./models/model.pth \
    --config_path ./models/config.json \
    --voices_path ./voices \
    --use_cuda \
    --port 5002

