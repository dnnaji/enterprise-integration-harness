import ballerina/http;
import ballerina/test;

final http:Client helloClient = check new ("http://localhost:9095/hello");

@test:Config {}
function testGreetFormalToneContract() returns error? {
    http:Response response = check helloClient->post("/greet", {
        name: "World",
        tone: "formal"
    });

    test:assertEquals(response.statusCode, 201);
    json payload = check response.getJsonPayload();
    GreetingOutcome outcome = check payload.cloneWithType(GreetingOutcome);
    test:assertEquals(outcome.route, "formal");
    test:assertEquals(outcome.message, "Hello, World.");
}

@test:Config {}
function testGreetCasualToneContract() returns error? {
    http:Response response = check helloClient->post("/greet", {
        name: "World",
        tone: "casual"
    });

    test:assertEquals(response.statusCode, 201);
    json payload = check response.getJsonPayload();
    GreetingOutcome outcome = check payload.cloneWithType(GreetingOutcome);
    test:assertEquals(outcome.route, "casual");
    test:assertEquals(outcome.message, "Hey World!");
}

@test:Config {}
function testGreetRejectsBlankNameContract() returns error? {
    http:Response response = check helloClient->post("/greet", {
        name: " ",
        tone: "formal"
    });

    test:assertEquals(response.statusCode, 400);
    json payload = check response.getJsonPayload();
    GreetingBadRequestBody badRequest = check payload.cloneWithType(GreetingBadRequestBody);
    test:assertEquals(badRequest.code, "INVALID_NAME");
    test:assertEquals(badRequest.message, "name is required");
}
