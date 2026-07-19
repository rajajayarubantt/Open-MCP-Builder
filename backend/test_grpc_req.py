from grpc_requests import Client
client = Client.get_by_endpoint("localhost:50052", file_paths=["../frontend/public/hello.proto"])
print("Registered services:", client.service_names)
