import ballerina/http;

public type GreetingRequest record {|
    string name;
    string tone = "casual";
    string locale = "en-US";
    string? idempotencyKey?;
|};

public type GreetingIntent record {|
    string name;
    string tone = "casual";
    string locale = "en-US";
    string? idempotencyKey?;
|};

public type GreetingOutcome record {|
    string route;
    string message;
|};

public type GreetingBadRequestBody record {|
    string code;
    string message;
|};

public type GreetingBadRequest record {|
    *http:BadRequest;
    GreetingBadRequestBody body;
|};
