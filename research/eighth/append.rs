                    // All inputs through dig seven are already committed.
                    // Only now check the second lookup against the live observation.
                    let mut shadow = world.clone();
                    let mut rem = left;
                    for keys in &route {
                        rem -= apply(&mut shadow, keys.clone());
                    }
                    assert_eq!(left - rem, 7);
                    let revealed = public(&shadow, t + route.len() as u16, rem);
                    let extension = &job["append"][arm][&name];
                    assert_eq!(json!(revealed), extension["o"]);
                    let tail: Vec<Vec<Input>> =
                        serde_json::from_value(extension["keys"].clone()).unwrap();
                    let mut route = route;
                    assert!(route.len() + tail.len() <= 12);
                    route.extend(tail);
