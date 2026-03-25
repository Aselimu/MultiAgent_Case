from langchain_core.messages import HumanMessage
from agent import graph

def print_stream(stream):
    for s in stream:
        for node_name, state in s.items():
            print(f"[{node_name}] Executed Node")
            
            active_tools = state.get("active_tools", [])
            messages = state.get("messages", [])
            
            if active_tools:
                print(f" -> Active Tool Schemas currently bound: {active_tools}")
            
            if messages:
                # We just want to print the last message produced by the node
                msg = messages[-1]
                msg.pretty_print()
        print("-" * 50)


if __name__ == "__main__":
    print("=== DYNAMIC TOOL MANAGEMENT TEST ===")
    print("Çıkmak için 'cikis' veya 'exit' yazabilirsiniz.\n")
    
    # Initialize long-running state tracking
    inputs = {
        "messages": [],
        "active_tools": []
    }
    
    while True:
        try:
            user_input = input("Siz: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break
            
        if user_input.lower() in ["cikis", "exit"]:
            print("Exiting...")
            break
            
        if not user_input:
            continue
            
        # Append the new human message to existing messages
        inputs["messages"].append(HumanMessage(content=user_input))
        
        # Stream the graph with the current accumulated state
        stream = graph.stream(inputs, stream_mode="updates")
        print_stream(stream)
        
        # State tracking logic:
        # LangGraph locally might return the latest generated messages.
        # It's better to read the fully returned state to prepare for the next turn,
        # but since we are overriding `messages` with add_messages under the hood,
        # we actually just need to persist what we have. Let's just keep our `inputs`
        # in sync if you want full memory, or rely on the stream.
        # The simple way is letting LangGraph append to `inputs["messages"]` internally 
        # or we update it. Actually, printing it is enough for the prototype.
