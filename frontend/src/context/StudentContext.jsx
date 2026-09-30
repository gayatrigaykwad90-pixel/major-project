import { createContext,useContext,useMemo,useState } from "react";
const StudentContext=createContext(null);
export function StudentProvider({children,initialProfile=null}) { const [profile,setProfile]=useState(initialProfile);const value=useMemo(()=>({profile,setProfile}),[profile]);return <StudentContext.Provider value={value}>{children}</StudentContext.Provider>; }
export function useStudent(){const value=useContext(StudentContext);if(!value)throw new Error("useStudent must be used inside StudentProvider");return value;}
