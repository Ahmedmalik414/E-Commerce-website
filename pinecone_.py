import os
import warnings
import json
from tqdm import tqdm
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

warnings.filterwarnings("ignore")
import tensorflow as tf
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
tf.get_logger().setLevel('ERROR')

from pinecone import Pinecone, ServerlessSpec
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
if not PINECONE_API_KEY:
    raise ValueError("PINECONE_API_KEY not found in environment variables. Please set it in .env file.")

os.environ["PINECONE_API_KEY"] = PINECONE_API_KEY
INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "luxora-supportt")  

def load_jsonl(file_path):
    print("\n" + "="*50)
    print("📂 STEP 1: LOADING JSONL FILE")
    print("="*50)

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"The file {file_path} was not found. Please check the path and ensure the file exists.")

    # Print file size for debugging
    file_size = os.path.getsize(file_path)
    print(f"📏 File size: {file_size} bytes")

    texts = []
    error_count = 0
    total_lines = 0

    # Try opening with utf-8-sig to handle BOM
    try:
        with open(file_path, "r", encoding="utf-8-sig") as f:
            lines = list(f)
            total_lines = len(lines)
            print(f"🔍 Found {total_lines} lines during initial count")
            if total_lines == 0:
                # Print first few bytes for debugging
                with open(file_path, "rb") as fb:
                    raw_content = fb.read(100)  # Read first 100 bytes
                    print(f"📜 First 100 bytes of file (raw): {raw_content}")
                raise ValueError(f"The file {file_path} appears empty (0 lines detected).")

    except UnicodeDecodeError as e:
        print(f"❌ UnicodeDecodeError: {e}. Trying with different encoding...")
        with open(file_path, "r", encoding="latin-1") as f:
            lines = list(f)
            total_lines = len(lines)
            print(f"🔍 Found {total_lines} lines with latin-1 encoding")

    # Process the lines
    print(f"Reading {total_lines} lines from {file_path}...")
    with open(file_path, "r", encoding="utf-8-sig") as f:
        for i, line in enumerate(tqdm(f, total=total_lines, desc="Loading lines")):
            if line.strip():
                try:
                    obj = json.loads(line)
                    combined_text = f"QUESTION: {obj['question']}\nANSWER: {obj['answer']}"
                    texts.append(combined_text)
                except (json.JSONDecodeError, KeyError) as e:
                    error_count += 1
                    print(f"Error on line {i + 1}: {e}. Skipping this line.")

    print(f"\n📊 Loading statistics:")
    print(f"✅ Total lines processed: {total_lines}")
    print(f"✅ Valid entries extracted: {len(texts)}")
    print(f"❌ Errors encountered: {error_count}")

    if len(texts) == 0:
        raise ValueError("No valid entries were extracted from the file. Check the JSONL format and keys ('question' and 'answer').")

    return texts

def split_texts(texts, chunk_size=500, chunk_overlap=50):
    print("\n" + "="*50)
    print("✂️ STEP 2: SPLITTING TEXT INTO CHUNKS PER ENTRY")
    print("="*50)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len
    )

    all_chunks = []
    for text in tqdm(texts, desc="Splitting texts"):
        chunks = splitter.split_text(text)
        all_chunks.append(chunks)

    total_chunks = sum(len(chunks) for chunks in all_chunks)
    print(f"\n📊 Chunking statistics:")
    if len(texts) > 0:
        print(f"🧩 Total chunks created: {total_chunks}")
        print(f"📝 Avg chunks per entry: {total_chunks / len(texts):.2f}")
    else:
        print("🧩 Total chunks created: 0 (No texts to split)")

    return all_chunks

def embed_chunk(embeddings_model, chunk):
    return embeddings_model.embed_query(chunk)

def generate_embeddings(all_chunks, max_workers=1):
    print("\n" + "="*50)
    print("🔢 STEP 3: GENERATING EMBEDDINGS WITH THREAD POOL")
    print("="*50)

    embeddings_model = HuggingFaceEmbeddings(model_name="thenlper/gte-large")
    print(f"⚙️ Using model: {embeddings_model.model_name}")

    all_vectors = []
    lock = threading.Lock()

    def embed_and_store(i, j, chunk):
        embedding = embed_chunk(embeddings_model, chunk)
        vector = {
            "id": f"{i}_{j}",
            "values": embedding,
            "metadata": {
                "text": chunk,
                "source_id": i,
                "chunk_num": j + 1,
                "length": len(chunk)
            }
        }
        with lock:
            all_vectors.append(vector)

    print(f"📊 Embedding all chunks with up to {max_workers} threads...\n")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = []
        for i, chunks in enumerate(all_chunks):
            for j, chunk in enumerate(chunks):
                futures.append(executor.submit(embed_and_store, i, j, chunk))

        for _ in tqdm(as_completed(futures), total=len(futures), desc="Generating embeddings"):
            pass

    print(f"\n✅ Generated {len(all_vectors)} embeddings")
    print(f"📏 Embedding dimension: {len(all_vectors[0]['values']) if all_vectors else 0}")

    return all_vectors

def upsert_embeddings(vectors, pinecone_api_key, index_name, batch_size=100):
    print("\n" + "="*50)
    print("📤 STEP 4: UPLOADING TO PINECONE")
    print("="*50)

    pc = Pinecone(api_key=pinecone_api_key)
    index_list = [idx.name for idx in pc.list_indexes()]

    if index_name not in index_list:
        print(f"🆕 Creating new index '{index_name}'...")
        pc.create_index(
            name=index_name,
            dimension=len(vectors[0]["values"]),
            metric='cosine',
            spec=ServerlessSpec(cloud='aws', region='us-east-1')
        )
        print(f"✅ Index '{index_name}' created successfully")
    else:
        print(f"ℹ️ Index '{index_name}' already exists")

    index = pc.Index(index_name)

    print(f"\n📤 Uploading {len(vectors)} vectors to Pinecone in batches of {batch_size}...")

    for i in tqdm(range(0, len(vectors), batch_size), desc="Uploading vectors"):
        batch = vectors[i:i+batch_size]
        index.upsert(batch)

    print("\n✅ Upload completed successfully!")
    print(f"📊 Total vectors in index: {index.describe_index_stats()['total_vector_count']}")

if __name__ == "__main__":
    print("🚀 STARTING LUXORA SUPPORT DATA PROCESSING PIPELINE")
    print("="*50 + "\n")

    FILE_PATH = "user_support_qa.jsonl"

    # Step 1: Load data
    try:
        texts = load_jsonl(FILE_PATH)
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ Error: {e}")
        exit(1)

    # Step 2: Split data per entry (smaller chunks for smaller dataset)
    all_chunks = split_texts(texts, chunk_size=500, chunk_overlap=50)

    # Step 3: Generate embeddings with parallelism (1 thread for smaller dataset)
    vectors = generate_embeddings(all_chunks, max_workers=1)

    # Step 4: Upload embeddings in smaller batches
    upsert_embeddings(vectors, PINECONE_API_KEY, INDEX_NAME, batch_size=100)

    print("\n" + "="*50)
    print("🎉 PROCESSING COMPLETE!")
    print("="*50)