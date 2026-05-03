import os
import subprocess
import sys
import time
import boto3
import mimetypes

BUCKET_NAME = 'zelij-home-prod'
CLOUDFRONT_DISTRIBUTION_ID = 'E27VZFDCDMXAIC'
PROJECT_DIR = os.path.dirname(__file__)
LOCAL_FOLDER = os.path.join(PROJECT_DIR, 'dist')


def build():
    print("Building project...")
    result = subprocess.run(['npm', 'run', 'build'], cwd=PROJECT_DIR)
    if result.returncode != 0:
        print("Build failed, aborting deploy.")
        sys.exit(1)
    print("✅ Build complete!\n")


def upload_folder_to_s3(local_folder, bucket_name):
    s3_client = boto3.client('s3')

    for root, dirs, files in os.walk(local_folder):
        for file in files:
            local_path = os.path.join(root, file)
            relative_path = os.path.relpath(local_path, local_folder)
            s3_key = relative_path.replace("\\", "/")
            content_type = mimetypes.guess_type(local_path)[0] or 'binary/octet-stream'

            print(f"Uploading {s3_key}...")
            try:
                s3_client.upload_file(
                    local_path,
                    bucket_name,
                    s3_key,
                    ExtraArgs={'ContentType': content_type}
                )
            except Exception as e:
                print(f"  Failed: {e}")

    print("\n✅ Upload complete!")


def invalidate_cloudfront(distribution_id):
    cf_client = boto3.client('cloudfront')
    response = cf_client.create_invalidation(
        DistributionId=distribution_id,
        InvalidationBatch={
            'Paths': {'Quantity': 1, 'Items': ['/*']},
            'CallerReference': str(time.time()),
        }
    )
    invalidation_id = response['Invalidation']['Id']
    print(f"Invalidation {invalidation_id} created, waiting for completion...")

    waiter = cf_client.get_waiter('invalidation_completed')
    waiter.wait(DistributionId=distribution_id, Id=invalidation_id)
    print("✅ CloudFront cache invalidated!")


build()
upload_folder_to_s3(LOCAL_FOLDER, BUCKET_NAME)
invalidate_cloudfront(CLOUDFRONT_DISTRIBUTION_ID)
