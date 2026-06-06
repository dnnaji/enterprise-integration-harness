import ballerina/http;

configurable int helloServicePort = 9090;
listener http:Listener helloListener = check new (helloServicePort);

service /hello on helloListener {
    resource function post greet(GreetingRequest request) returns GreetingOutcome|GreetingBadRequest {
        if request.name.trim().length() == 0 {
            return {
                body: {
                    code: "INVALID_NAME",
                    message: "name is required"
                }
            };
        }

        return executeGreetingFlow(request);
    }
}
