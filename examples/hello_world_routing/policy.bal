public isolated function routeFromTone(string tone) returns string {
    if tone == "formal" {
        return "formal";
    }
    return "casual";
}

public isolated function messageForRoute(string route, string name) returns string {
    if route == "formal" {
        return string `Hello, ${name}.`;
    }
    return string `Hey ${name}!`;
}
