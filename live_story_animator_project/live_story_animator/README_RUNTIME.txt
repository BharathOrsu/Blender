Runtime demo project for a 20-second martial arts training animatic based on the uploaded reference image.

Run locally:
python main.py --prompt "create a 20 second animation of the person in the uploaded image to train for martial arts" --image assets/reference.png --duration 20

Docker:
docker build -t live_story_animator .
docker run --rm -v $(pwd)/output:/app/output live_story_animator
